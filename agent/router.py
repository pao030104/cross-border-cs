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
    payload = {
        "model": API_MODEL,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
    }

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
    reply = data["choices"][0]["message"]["content"]
    # 清理无效字符（代理对等）
    reply = reply.encode("utf-8", errors="replace").decode("utf-8")

    result = {
        "reply": reply,
        "language": lang,
        "language_name": lang_name,
        "latency_ms": latency,
    }
    if rag_sources:
        result["rag_sources"] = rag_sources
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
