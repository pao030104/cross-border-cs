"""退款规则查询工具（Mock）

根据售后场景查询对应的退款政策和处理流程。
"""

import json


def get_refund_policy(situation: str) -> str:
    """查询退款/售后政策

    Args:
        situation: 售后场景，可选值:
            - "unshipped": 未发货取消退款
            - "quality_issue": 质量问题退款
            - "not_as_described": 与描述不符
            - "change_mind": 七天无理由退货
            - "damaged": 商品破损

    Returns:
        JSON 字符串，包含退款政策说明
    """
    policies = {
        "unshipped": {
            "policy": "未发货订单取消退款",
            "description": "订单未发货前可免费取消，全额原路退款。通常 1-3 个工作日到账。",
            "conditions": ["订单状态必须为 processing 或 pending", "无需承担任何费用"],
            "process": "在订单页面点击「取消订单」→ 系统自动审核 → 退款原路返回",
            "estimated_time": "1-3 个工作日",
        },
        "quality_issue": {
            "policy": "质量问题退货退款",
            "description": "商品存在破损、功能故障等质量问题，卖家承担所有费用（含运费）。",
            "conditions": ["签收后 15 天内可申请", "需提供质量问题的照片或视频证据"],
            "process": "申请售后 → 上传证据 → 审核通过 → 卖家提供免费退货标签 → 退货 → 退款",
            "estimated_time": "仓库签收后 3-5 个工作日",
        },
        "not_as_described": {
            "policy": "与描述不符",
            "description": "商品与页面描述不一致（颜色、尺寸、功能等），卖家承担运费。",
            "conditions": ["签收后 15 天内可申请", "需提供与描述不符的对比证据"],
            "process": "申请售后 → 上传对比证据 → 审核 → 退货退款或部分退款",
            "estimated_time": "审核 1-2 个工作日，退款 3-5 个工作日",
        },
        "change_mind": {
            "policy": "七天无理由退货",
            "description": "买家签收次日起 7 天内，商品保持原包装/未使用/吊牌完好，可无理由退货。",
            "conditions": ["签收次日起 7 天内", "商品未使用、吊牌完好、原包装完整", "非质量问题，运费由买家承担"],
            "process": "申请退货 → 系统审核 → 买家自行寄回 → 仓库收货 → 退款",
            "estimated_time": "仓库签收后 3-5 个工作日",
        },
        "damaged": {
            "policy": "商品破损",
            "description": "收到时商品已破损，可申请全额退款（含运费）或补发。",
            "conditions": ["签收后 48 小时内反馈", "需提供破损照片（外包装+商品）"],
            "process": "联系客服 → 提供破损照片 → 审核 → 选择退款或补发",
            "estimated_time": "审核 1-2 个工作日",
        },
    }

    situation = situation.strip().lower()
    if situation in policies:
        return json.dumps(policies[situation], ensure_ascii=False, indent=2)
    else:
        return json.dumps({
            "error": f"未知售后场景: {situation}",
            "available_situations": list(policies.keys()),
        }, ensure_ascii=False)
