"""工具注册表 — 定义 OpenAI 格式的 tool 定义，统一调度"""

from .order_tool import get_order_status
from .tracking_tool import get_tracking_info
from .refund_tool import get_refund_policy
from .handoff_tool import request_human_handoff

# ─── Tool 定义（OpenAI Function Calling 格式） ─────────────
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "根据订单号查询订单状态、商品信息、物流单号",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "订单号，格式如 ORD-2024-001",
                    },
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_tracking_info",
            "description": "根据运单号查询物流轨迹，包含每一步的时间、地点和状态",
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {
                        "type": "string",
                        "description": "运单号，格式如 SF-1234567890",
                    },
                },
                "required": ["tracking_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_refund_policy",
            "description": "查询退款或售后的处理政策，按场景获取详细的退款条件、流程和时效",
            "parameters": {
                "type": "object",
                "properties": {
                    "situation": {
                        "type": "string",
                        "enum": ["unshipped", "quality_issue", "not_as_described", "change_mind", "damaged"],
                        "description": "售后场景: unshipped(未发货取消), quality_issue(质量问题), not_as_described(描述不符), change_mind(七天无理由), damaged(破损)",
                    },
                },
                "required": ["situation"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_human_handoff",
            "description": "当用户的问题超出售后客服范围、需要人工审核、用户情绪极度激动或涉及法律问题时，调用此工具请求转接人工客服。仅在确实无法处理时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "转人工的原因说明",
                    },
                },
                "required": ["reason"],
            },
        },
    },
]

# ─── 名称到处理函数的映射 ───────────────────────────────
TOOL_HANDLERS = {
    "get_order_status": get_order_status,
    "get_tracking_info": get_tracking_info,
    "get_refund_policy": get_refund_policy,
    "request_human_handoff": request_human_handoff,
}


def get_tool_schemas() -> list[dict]:
    """返回 OpenAI API 格式的 tool 定义列表"""
    return TOOL_DEFINITIONS


async def execute_tool(name: str, args: dict) -> str:
    """执行工具并返回结果（JSON 字符串）

    Args:
        name: 工具名称
        args: 参数字典

    Returns:
        工具执行结果（字符串形式，可直接作为 tool role 的 content）
    """
    handler = TOOL_HANDLERS.get(name)
    if not handler:
        return f'{{"error": "未知工具: {name}"}}'

    try:
        result = handler(**args)
        return result
    except TypeError as e:
        return f'{{"error": "工具参数错误: {e}"}}'
    except Exception as e:
        return f'{{"error": "工具执行异常: {type(e).__name__}: {e}"}}'
