"""物流查询工具（Mock）

根据运单号查询物流轨迹和当前状态。
"""

import json
from pathlib import Path

from config import MOCK_TRACKING_FILE


def get_tracking_info(tracking_number: str) -> str:
    """查询物流轨迹

    Args:
        tracking_number: 运单号，如 SF-1234567890

    Returns:
        JSON 字符串，包含物流轨迹列表或错误提示
    """
    tracking_file = Path(MOCK_TRACKING_FILE)
    if not tracking_file.exists():
        return json.dumps({"error": f"物流数据文件不存在: {MOCK_TRACKING_FILE}"}, ensure_ascii=False)

    try:
        with open(tracking_file, encoding="utf-8") as f:
            all_tracking = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        return json.dumps({"error": f"读取物流数据失败: {e}"}, ensure_ascii=False)

    if tracking_number in all_tracking:
        events = all_tracking[tracking_number]
        latest = events[-1] if events else {}
        return json.dumps({
            "tracking_number": tracking_number,
            "current_status": latest.get("status", "unknown"),
            "current_location": latest.get("location", ""),
            "last_update": latest.get("time", ""),
            "events": events,
        }, ensure_ascii=False, indent=2)

    return json.dumps({"error": f"未找到运单: {tracking_number}"}, ensure_ascii=False)
