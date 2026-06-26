"""Agent 主路由：接收用户消息 -> 检测语言 -> 调 LLM -> 返回回复"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from config import (
    API_BASE_URL,
    API_KEY,
    API_MODEL,
    SYSTEM_PROMPT,
    TEMPERATURE,
    MAX_TOKENS,
    TIMEOUT_SECONDS,
    HANDOFF_TRIGGER,
    logger,
)
from core.language import detect_language, language_name
from core.retriever import search as kb_search
from agent.tools.registry import get_tool_schemas, execute_tool

# ─── httpx 客户端池（复用连接，避免每次创建新连接） ───────
_HTTPX_CLIENT: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    """获取复用 http 客户端（连接池）"""
    global _HTTPX_CLIENT
    if _HTTPX_CLIENT is None or _HTTPX_CLIENT.is_closed:
        limits = httpx.Limits(max_keepalive_connections=10, max_connections=20)
        _HTTPX_CLIENT = httpx.AsyncClient(timeout=TIMEOUT_SECONDS, limits=limits)
    return _HTTPX_CLIENT


async def _llm_call(
    payload: dict,
    stream: bool = False,
) -> dict:
    """封装 LLM API 调用，带重试

    Args:
        payload: 请求体
        stream: 是否流式

    Returns:
        {"data": dict | None, "error": str | None}
    """
    url = f"{API_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    if stream:
        payload["stream"] = True

    client = _get_http_client()
    for attempt in range(2):
        try:
            if stream:
                return {"data": client.stream("POST", url, headers=headers, json=payload)}
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            return {"data": resp.json()}
        except httpx.TimeoutException:
            logger.warning("LLM 调用超时 (第 %d 次)", attempt + 1)
            if attempt == 0:
                continue
            return {"error": "timeout"}
        except httpx.HTTPStatusError as e:
            logger.error("LLM 返回 HTTP %d: %s", e.response.status_code, e.response.text[:200])
            return {"error": f"http_{e.response.status_code}"}
        except Exception as e:
            logger.error("LLM 调用异常: %s: %s", type(e).__name__, e)
            return {"error": str(e)}


async def chat(
    user_message: str,
    history: list[dict] | None = None,
    use_rag: bool = True,
) -> dict:
    """处理用户消息并返回回复

    Args:
        user_message: 用户输入文本
        history: 历史消息列表（OpenAI 格式），用于多轮对话
        use_rag: 是否启用知识库检索

    Returns:
        {"reply": str, "language": str, "language_name": str, "latency_ms": int, ...}
    """
    lang = detect_language(user_message)
    lang_name = language_name(lang)

    # RAG: 检索相关知识
    rag_sources: list[dict] = []
    if use_rag:
        rag_sources = kb_search(user_message)

    # 构建 Prompt
    system_content = SYSTEM_PROMPT
    system_content += f"\n\n当前用户消息的语言是「{lang_name}」。请务必用「{lang_name}」回复，不要沿用历史对话的语言。"

    if rag_sources:
        context_parts = []
        for i, src in enumerate(rag_sources, 1):
            context_parts.append(f"[{i}] {src['title']}：{src['content']}")
        context = "\n\n".join(context_parts)
        system_content += "\n\n## 以下是从知识库中检索到的相关规则，请参考这些规则回答：\n\n" f"{context}"

    messages = [{"role": "system", "content": system_content}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    tools = get_tool_schemas() if use_rag else None
    payload: dict[str, Any] = {
        "model": API_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }
    if tools:
        payload["tools"] = tools

    start = time.monotonic()
    result = await _llm_call(payload)
    latency = int((time.monotonic() - start) * 1000)

    if "error" in result:
        messages = {
            "timeout": ("[超时] 请求超时，请稍后再试。", "timeout"),
            "http_": ("[错误] API 返回异常，请联系管理员。", "http"),
        }
        for key, (reply, err_type) in messages.items():
            if result["error"].startswith(key):
                return _build_result(reply, lang, lang_name, latency, rag_sources, None, False, err_type)
        return _build_result(f"[错误] 连接失败: {result['error']}", lang, lang_name, latency, rag_sources, None, False, "error")

    data = result["data"]
    message = data["choices"][0]["message"]

    # ─── V3+ 工具调用处理 ─────────────────────────────
    tool_calls = message.get("tool_calls")
    tool_results: list[dict] | None = None

    if tool_calls:
        messages.append({
            "role": "assistant",
            "content": message.get("content") or None,
            "tool_calls": [
                {"id": tc["id"], "type": "function",
                 "function": {"name": tc["function"]["name"],
                              "arguments": tc["function"]["arguments"]}}
                for tc in tool_calls
            ],
        })

        handoff_flag = False
        tool_results = []
        for tc in tool_calls:
            tool_name = tc["function"]["name"]
            try:
                tool_args: dict = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                tool_args = {}

            if tool_name == "request_human_handoff":
                handoff_flag = True

            tool_result = await execute_tool(tool_name, tool_args)
            tool_results.append({"tool_name": tool_name, "result": tool_result})

            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": tool_result,
            })

        # 纯转人工场景
        if handoff_flag and len(tool_calls) == 1 and all(tc["function"]["name"] == "request_human_handoff" for tc in tool_calls):
            reply = "我们已收到您的请求，正在为您转接人工客服，请耐心等待。"
            return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results, True)

        # 第二轮调用：把工具结果交给 LLM 生成最终回复
        payload["messages"] = messages
        start2 = time.monotonic()
        result2 = await _llm_call(payload)

        latency += int((time.monotonic() - start2) * 1000)
        if "error" in result2:
            return _build_result("[错误] 生成回复失败，请重试。", lang, lang_name, latency, rag_sources, tool_results, False, result2["error"])

        reply = result2["data"]["choices"][0]["message"]["content"] or ""
    else:
        reply = message.get("content") or ""

    reply = reply.encode("utf-8", errors="replace").decode("utf-8")
    reply, handoff = _check_handoff(reply)
    if not handoff and tool_calls:
        handoff = any(tc["function"]["name"] == "request_human_handoff" for tc in tool_calls)

    return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results, handoff)


# ─── V4+ SSE 流式版 ──────────────────────────────────


async def chat_stream(
    user_message: str,
    history: list[dict] | None = None,
    use_rag: bool = True,
) -> AsyncGenerator[dict, None]:
    """SSE 流式版 chat — 逐 token 产出事件

    事件类型:
        {"type": "rag_sources", "data": [...]}
        {"type": "tool_call",   "data": {"tool_name": "...", "result": "..."}}
        {"type": "token",       "data": "文本片段"}
        {"type": "metadata",    "data": {"language": "...", "language_name": "...", "latency_ms": N}}
        {"type": "done"}
        {"type": "error",       "data": "错误信息"}
    """
    lang = detect_language(user_message)
    lang_name = language_name(lang)
    total_latency = 0
    start_total = time.monotonic()

    # ── RAG ───────────────────────────────────────────
    rag_sources: list[dict] = []
    if use_rag:
        rag_sources = kb_search(user_message)
        if rag_sources:
            yield {"type": "rag_sources", "data": rag_sources}

    # ── 构建 Prompt ──────────────────────────────────
    system_content = SYSTEM_PROMPT
    system_content += f"\n\n当前用户消息的语言是「{lang_name}」。请务必用「{lang_name}」回复，不要沿用历史对话的语言。"
    if rag_sources:
        context_parts = []
        for i, src in enumerate(rag_sources, 1):
            context_parts.append(f"[{i}] {src['title']}：{src['content']}")
        context = "\n\n".join(context_parts)
        system_content += "\n\n## 以下是从知识库中检索到的相关规则，请参考这些规则回答：\n\n" f"{context}"

    messages = [{"role": "system", "content": system_content}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    tools = get_tool_schemas() if use_rag else None

    # ── 第一轮：非流式 + tools ──────────────────────
    payload: dict[str, Any] = {
        "model": API_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }
    if tools:
        payload["tools"] = tools

    start = time.monotonic()
    result = await _llm_call(payload)
    total_latency += int((time.monotonic() - start) * 1000)

    if "error" in result:
        yield {"type": "error", "data": "请求超时或连接失败，请稍后再试。"}
        yield {"type": "done"}
        return

    data = result["data"]
    message = data["choices"][0]["message"]
    tool_calls = message.get("tool_calls")

    # ── 处理工具调用 ──────────────────────────────────
    if tool_calls:
        messages.append({
            "role": "assistant",
            "content": message.get("content") or None,
            "tool_calls": [
                {"id": tc["id"], "type": "function",
                 "function": {"name": tc["function"]["name"],
                              "arguments": tc["function"]["arguments"]}}
                for tc in tool_calls
            ],
        })

        handoff_flag = False
        for tc in tool_calls:
            tool_name = tc["function"]["name"]
            try:
                tool_args: dict = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                tool_args = {}

            if tool_name == "request_human_handoff":
                handoff_flag = True

            tool_result = await execute_tool(tool_name, tool_args)
            yield {"type": "tool_call", "data": {"tool_name": tool_name, "result": tool_result}}

            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": tool_result,
            })

        # 纯转人工场景，不经过第二轮流式
        if handoff_flag and len(tool_calls) == 1 and all(tc["function"]["name"] == "request_human_handoff" for tc in tool_calls):
            yield {"type": "token", "data": "我们已收到您的请求，正在为您转接人工客服，请耐心等待。"}
            yield {"type": "metadata", "data": {
                "language": lang, "language_name": lang_name,
                "latency_ms": int((time.monotonic() - start) * 1000),
            }}
            yield {"type": "handoff", "data": {"suggested": True}}
            yield {"type": "done"}
            return

        payload["messages"] = messages
        start2 = time.monotonic()
    else:
        start2 = time.monotonic()

    # ── 第二轮：流式输出最终回复 ──────────────────────
    stream_payload = {
        "model": API_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "stream": True,
    }
    if tools and tool_calls:
        stream_payload["tools"] = tools

    collected_tokens: list[str] = []
    try:
        stream_result = await _llm_call(stream_payload, stream=True)
        if "error" in stream_result:
            yield {"type": "error", "data": "生成回复失败，请重试。"}
            yield {"type": "done"}
            return

        resp_cm = stream_result["data"]
        async with resp_cm as resp:
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                chunk_str = line[6:]
                if chunk_str.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(chunk_str)
                except json.JSONDecodeError:
                    continue

                delta = (chunk.get("choices") or [{}])[0].get("delta", {})
                content = delta.get("content", "")
                if content:
                    collected_tokens.append(content)
                    yield {"type": "token", "data": content}

    except Exception as e:
        logger.error("流式输出异常: %s", e)
        yield {"type": "error", "data": "生成回复异常，请重试。"}
        yield {"type": "done"}
        return

    total_latency += int((time.monotonic() - start2) * 1000)

    # ── 清理无效字符并产出元信息 ─────────────────────
    full_reply = "".join(collected_tokens)
    full_reply = full_reply.encode("utf-8", errors="replace").decode("utf-8")

    full_reply, handoff = _check_handoff(full_reply)
    if not handoff and tool_calls:
        handoff = any(tc["function"]["name"] == "request_human_handoff" for tc in tool_calls)
    if handoff:
        yield {"type": "token_clear", "data": full_reply}

    yield {"type": "metadata", "data": {
        "language": lang,
        "language_name": lang_name,
        "latency_ms": total_latency,
    }}
    if handoff:
        yield {"type": "handoff", "data": {"suggested": True}}
    yield {"type": "done"}


def _check_handoff(reply: str) -> tuple[str, bool]:
    """检测回复中是否包含转人工标记，如有则移除标记"""
    if HANDOFF_TRIGGER in reply:
        cleaned = reply.replace(HANDOFF_TRIGGER, "").strip()
        return cleaned, True
    return reply, False


def _build_result(
    reply: str,
    lang: str,
    lang_name: str,
    latency_ms: int,
    rag_sources: list | None,
    tool_calls: list | None,
    handoff: bool = False,
    error: str | None = None,
) -> dict:
    """构造统一的返回字典"""
    result = {
        "reply": reply,
        "language": lang,
        "language_name": lang_name,
        "latency_ms": latency_ms,
    }
    if rag_sources:
        result["rag_sources"] = rag_sources
    if tool_calls:
        result["tool_calls"] = tool_calls
    if handoff:
        result["handoff"] = True
    if error:
        result["error"] = error
    return result


# ─── 给 CLI 用的同步包装 ─────────────────────────────


def chat_sync(
    user_message: str,
    history: list[dict] | None = None,
    use_rag: bool = True,
) -> dict:
    """同步版 chat（CLI 用）"""
    return asyncio.run(chat(user_message, history, use_rag))