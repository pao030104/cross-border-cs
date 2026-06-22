"""Agent 主路由：接收用户消息 → 检测语言 → 调 LLM → 返回回复"""

import json
import time
import httpx

from config import (
    API_BASE_URL,
    API_KEY,
    API_MODEL,
    SYSTEM_PROMPT,
    TEMPERATURE,
    MAX_TOKENS,
    TIMEOUT_SECONDS,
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
        for tc in tool_calls:
            tool_name = tc["function"]["name"]
            try:
                tool_args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                tool_args = {}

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

    return _build_result(reply, lang, lang_name, latency, rag_sources, tool_results if tool_calls else None)


def _build_result(
    reply: str,
    lang: str,
    lang_name: str,
    latency_ms: int,
    rag_sources: list | None,
    tool_calls: list | None,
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
