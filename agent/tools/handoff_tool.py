"""转人工工具（V5+）

当 LLM 认为需要转人工时调用此工具。
"""

import json


def request_human_handoff(reason: str = "") -> str:
    """请求转接人工客服

    Args:
        reason: 转人工的原因说明

    Returns:
        JSON 字符串，确认转人工请求已接收
    """
    return json.dumps({
        "handoff": True,
        "reason": reason,
        "message": "已收到您的转人工请求，我们会尽快为您安排人工客服处理。请耐心等待。",
    }, ensure_ascii=False)
