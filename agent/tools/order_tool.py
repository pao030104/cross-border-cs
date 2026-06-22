"""订单查询工具（Mock）

根据订单号查询订单状态、商品信息。
"""

import json
from pathlib import Path

from config import MOCK_ORDERS_FILE


def get_order_status(order_id: str) -> str:
    """查询订单状态

    Args:
        order_id: 订单号，如 ORD-2024-001

    Returns:
        JSON 字符串，包含订单信息或错误提示
    """
    orders_file = Path(MOCK_ORDERS_FILE)
    if not orders_file.exists():
        return json.dumps({"error": f"订单数据文件不存在: {MOCK_ORDERS_FILE}"}, ensure_ascii=False)

    try:
        with open(orders_file, encoding="utf-8") as f:
            orders = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        return json.dumps({"error": f"读取订单数据失败: {e}"}, ensure_ascii=False)

    for order in orders:
        if order["order_id"] == order_id:
            return json.dumps(order, ensure_ascii=False, indent=2)

    return json.dumps({"error": f"未找到订单: {order_id}"}, ensure_ascii=False)
