"""Agent 主路由：接收用户消息 → 检测语言 → 调 LLM → 返回回复"""

import json
import time
from collections.abc import AsyncGenerator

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
)
from core.language import detect_language, language_name
from core.retriever import search as kb_search
from agent.tools.registry import get_tool_schemas, execute_tool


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
        {
            "reply": "LLM 回复内容",
            "language": "检测到的语言代码",
            "language_name": "语言可读名称",
            "latency_ms": 响应时间(毫秒),
            "rag_sources": [检索到的知识]（仅 use_rag=True 时）,
        }
    """
    lang = detect_language(user_message)
    lang_name = language_name(lang)

    # RAG: 检索相关知识
    rag_sources = []
    if use_rag:
        rag_sources = kb_search(user_message)

    # 构建 Prompt
    system_content = SYSTEM_PROMPT

    if rag_sources:
        context_parts = []
        for i, src in enumerate(rag_sources, 1):
            context_parts.append(f"[{i}] {src['title']}：{src['content']}")
        context = "\n\n".join(context_parts)
        system_content += (
            "\n\n## 以下是从知识库中检索到的相关规则，请参考这些规则回答：\n\n"
            f"{context}"
        )

    messages = [{"role": "system", "content": system_content}]

    if history:
        messages.extend(history)

    messages.append({"role": "user", "content": user_message})

    # 调 LLM API
    url = f"{API_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    # V3+ 加入工具调用
    tools = get_tool_schemas() if use_rag else None

    payload = {
        "model": API_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }
    if tools:
        payload["tools"] = tools

    start = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except httpx.TimeoutException:
        return {
            "reply": "[超时] 请求超时，请稍后再试。",
            "language": lang,
            "language_name": lang_name,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": "timeout",
        }
    except httpx.HTTPStatusError as e:
        return {
            "reply": f"[错误] API 返回状态码 {e.response.status_code}，请联系管理员。",
            "language": lang,
            "language_name": lang_name,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": f"http_{e.response.status_code}",
        }
    except Exception as e:
        return {
            "reply": f"[错误] 连接失败: {type(e).__name__}。",
            "language": lang,
            "language_name": lang_name,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": str(e),
        }

    latency = int((time.monotonic() - start) * 1000)
    message = data["choices"][0]["message"]

    # ─── V3+ 工具调用处理 ─────────────────────────────
    tool_calls = message.get("tool_calls")
    tool_results = []

    if tool_calls:
        # 将 LLM 的工具调用请求加入 messages
        messages.append({
            "role": "assistant",
            "content": message.get("content") or None,
            "tool_calls": [
                {
                    "id": tc["id"],
                    "type": "function",
                    "function": {
                        "name": tc["function"]["name"],
                        "arguments": tc["function"]["arguments"],
                    },
                }
                for tc in tool_calls
            ],
        })

        # 执行每个工具
        handoff_flag = False
        for tc in tool_calls:
            tool_name = tc["function"]["name"]
            try:
                tool_args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                tool_args = {}

            # V5+ 转人工工具特殊处理
            if tool_name == "request_human_handoff":
                handoff_flag = True

            tool_result = await execute_tool(tool_name, tool_args)
            tool_results.append({
                "tool_name": tool_name,
                "result": tool_result,
            })

            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": tool_result,
            })

        # 如果只是转人工，没有其他工具，直接返回
        if handoff_flag and len(tool_calls) == 1 and all(tc["function"]["name"] == "request_human_handoff" for tc in tool_calls):
            reply = "我们已收到您的请求，正在为您转接人工客服，请耐心等待。"
            latency = int((time.monotonic() - start) * 1000)
            return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results, handoff=True)

        # 第二轮调用：把工具结果交给 LLM 生成最终回复
        payload["messages"] = messages
        # tools 已经在 payload 中，不需要再传 — 保持一致性
        start2 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                resp2 = await client.post(url, headers=headers, json=payload)
                resp2.raise_for_status()
                data2 = resp2.json()
        except httpx.TimeoutException:
            reply = "[超时] 查询工具结果后生成回复超时，请重试。"
            latency2 = int((time.monotonic() - start2) * 1000)
            latency += latency2
            return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results)
        except Exception as e:
            reply = f"[错误] 生成回复失败: {type(e).__name__}。"
            latency2 = int((time.monotonic() - start2) * 1000)
            latency += latency2
            return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results)

        latency2 = int((time.monotonic() - start2) * 1000)
        latency += latency2
        reply = data2["choices"][0]["message"]["content"]
    else:
        reply = message.get("content") or ""

    # 清理无效字符（代理对等）
    reply = reply.encode("utf-8", errors="replace").decode("utf-8")

    # V5+ 转人工检测（文本标记 + 工具调用标记）
    reply, handoff = _check_handoff(reply)
    if not handoff and tool_calls:
        # 检查是否有转人工工具被调用
        handoff = any(tc["function"]["name"] == "request_human_handoff" for tc in tool_calls)

    return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results if tool_calls else None, handoff)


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
    rag_sources = []
    if use_rag:
        rag_sources = kb_search(user_message)
        if rag_sources:
            yield {"type": "rag_sources", "data": rag_sources}

    # ── 构建 Prompt ──────────────────────────────────
    system_content = SYSTEM_PROMPT
    if rag_sources:
        context_parts = []
        for i, src in enumerate(rag_sources, 1):
            context_parts.append(f"[{i}] {src['title']}：{src['content']}")
        context = "\n\n".join(context_parts)
        system_content += (
            "\n\n## 以下是从知识库中检索到的相关规则，请参考这些规则回答：\n\n"
            f"{context}"
        )

    messages = [{"role": "system", "content": system_content}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    url = f"{API_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    tools = get_tool_schemas() if use_rag else None

    # ── 第一轮：非流式 + tools，判断是否需要工具调用 ────
    payload = {
        "model": API_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }
    if tools:
        payload["tools"] = tools

    start = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except httpx.TimeoutException:
        yield {"type": "error", "data": "请求超时，请稍后再试。"}
        yield {"type": "done"}
        return
    except Exception as e:
        yield {"type": "error", "data": f"连接失败: {type(e).__name__}"}
        yield {"type": "done"}
        return

    total_latency += int((time.monotonic() - start) * 1000)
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
                tool_args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                tool_args = {}

            # V5+ 转人工工具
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
                "language": lang, "language_name": lang_name, "latency_ms": int((time.monotonic() - start) * 1000),
            }}
            yield {"type": "handoff", "data": {"suggested": True}}
            yield {"type": "done"}
            return

        # 第二轮调用前重置 payload 的 messages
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
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            async with client.stream("POST", url, headers=headers, json=stream_payload) as resp:
                resp.raise_for_status()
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

    except httpx.TimeoutException:
        yield {"type": "error", "data": "生成回复超时，请重试。"}
        yield {"type": "done"}
        return
    except Exception as e:
        yield {"type": "error", "data": f"生成回复失败: {type(e).__name__}"}
        yield {"type": "done"}
        return

    total_latency += int((time.monotonic() - start2) * 1000)

    # ── 清理无效字符并产出元信息 ─────────────────────
    full_reply = "".join(collected_tokens)
    full_reply = full_reply.encode("utf-8", errors="replace").decode("utf-8")

    # V5+ 转人工检测（文本标记 + 工具调用标记）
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
    """检测回复中是否包含转人工标记，如有则移除标记

    Args:
        reply: LLM 原始回复

    Returns:
        (cleaned_reply, handoff) — cleaned_reply 是移除标记后的文本，
        handoff 为 True 表示需要转人工
    """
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
    return result


# ─── 给 CLI 用的同步包装 ─────────────────────────────

import asyncio


def chat_sync(
    user_message: str,
    history: list[dict] | None = None,
    use_rag: bool = True,
) -> dict:
    """同步版 chat（CLI 用）"""
    return asyncio.run(chat(user_message, history, use_rag))
