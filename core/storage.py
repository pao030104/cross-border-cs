"""对话记录存储 — JSON 文件，每个会话一条记录"""

import json
import os
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from threading import Lock

from config import CONVERSATIONS_DIR
from core.language import detect_language

_lock = Lock()


def _ensure_dir():
    Path(CONVERSATIONS_DIR).mkdir(parents=True, exist_ok=True)


def _session_path(session_id: str) -> Path:
    return Path(CONVERSATIONS_DIR) / f"{session_id}.json"


def create_session() -> str:
    """创建新会话，返回 session_id"""
    session_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    session = {
        "session_id": session_id,
        "created_at": now,
        "updated_at": now,
        "messages": [],
        "feedback": [],      # 每条消息的反馈 {"msg_index": int, "rating": "good"|"bad"}
        "language": "",      # V6+ 第一条用户消息的语言，统计用
        "status": "ai",      # V5+ 会话状态: "ai" | "human"（转人工后）
        "handoff_at": None,  # V5+ 转人工时间
    }
    _ensure_dir()
    with _lock:
        with open(_session_path(session_id), "w", encoding="utf-8") as f:
            json.dump(session, f, ensure_ascii=False, indent=2)
    return session_id


def append_message(session_id: str, role: str, content: str):
    """追加一条消息

    Args:
        session_id: 会话 ID
        role: "user" 或 "assistant"
        content: 消息内容
    """
    path = _session_path(session_id)
    if not path.exists():
        raise FileNotFoundError(f"会话不存在: {session_id}")

    # 清理内容中的无效字符
    content = _clean_content(content)

    with _lock:
        with open(path, encoding="utf-8") as f:
            session = json.load(f)

        # V6+ 第一条用户消息自动检测语言
        if role == "user" and not session.get("language"):
            session["language"] = detect_language(content)

        session["messages"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        session["updated_at"] = datetime.now(timezone.utc).isoformat()

        with open(path, "w", encoding="utf-8") as f:
            json.dump(session, f, ensure_ascii=False, indent=2)


def _clean_content(text: str) -> str:
    """清理文本中的无效字符（如代理对代理字符）"""
    return text.encode("utf-8", errors="replace").decode("utf-8")


def add_feedback(session_id: str, msg_index: int, rating: str):
    """为某条回复添加反馈

    Args:
        session_id: 会话 ID
        msg_index: 消息在 messages 列表中的索引
        rating: "good" 或 "bad"
    """
    path = _session_path(session_id)
    if not path.exists():
        raise FileNotFoundError(f"会话不存在: {session_id}")

    with _lock:
        with open(path, encoding="utf-8") as f:
            session = json.load(f)

        session["feedback"].append({
            "msg_index": msg_index,
            "rating": rating,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        with open(path, "w", encoding="utf-8") as f:
            json.dump(session, f, ensure_ascii=False, indent=2)


def get_session(session_id: str) -> dict | None:
    """获取完整会话记录"""
    path = _session_path(session_id)
    if not path.exists():
        return None
    with _lock:
        with open(path, encoding="utf-8") as f:
            return json.load(f)


def mark_handoff(session_id: str) -> dict | None:
    """将会话标记为转人工状态

    Args:
        session_id: 会话 ID

    Returns:
        更新后的 session dict，会话不存在返回 None
    """
    path = _session_path(session_id)
    if not path.exists():
        return None

    now = datetime.now(timezone.utc).isoformat()
    with _lock:
        with open(path, encoding="utf-8") as f:
            session = json.load(f)

        session["status"] = "human"
        session["handoff_at"] = now
        session["updated_at"] = now

        with open(path, "w", encoding="utf-8") as f:
            json.dump(session, f, ensure_ascii=False, indent=2)

    return session


def get_session_status(session_id: str) -> str:
    """返回会话状态: 'ai' | 'human' | 'unknown'"""
    path = _session_path(session_id)
    if not path.exists():
        return "unknown"
    with _lock:
        with open(path, encoding="utf-8") as f:
            session = json.load(f)
    return session.get("status", "ai")


def list_sessions(
    page: int = 1,
    per_page: int = 50,
    status: str = "all",
    sort: str = "created_at",
    order: str = "desc",
) -> dict:
    """列出会话，支持分页、筛选和排序

    Args:
        page: 页码（从 1 开始）
        per_page: 每页条数（最大 200）
        status: 筛选 "all" | "ai" | "human"
        sort: 排序字段 "created_at" | "updated_at" | "message_count"
        order: "asc" | "desc"

    Returns:
        {"sessions": [...], "total": int, "page": int,
         "per_page": int, "total_pages": int}
    """
    _ensure_dir()

    # 读取所有会话文件
    all_files = sorted(
        Path(CONVERSATIONS_DIR).glob("*.json"),
        key=os.path.getmtime,
        reverse=True,
    )

    all_sessions = []
    for f in all_files:
        try:
            with open(f, encoding="utf-8") as fh:
                s = json.load(fh)
        except (json.JSONDecodeError, OSError):
            continue

        all_sessions.append({
            "session_id": s["session_id"],
            "created_at": s["created_at"],
            "updated_at": s.get("updated_at", s["created_at"]),
            "message_count": len(s.get("messages", [])),
            "feedback_count": len(s.get("feedback", [])),
            "status": s.get("status", "ai"),
            "language": s.get("language", ""),
        })

    # 筛选
    if status != "all":
        all_sessions = [s for s in all_sessions if s["status"] == status]

    # 排序
    rev = order == "desc"
    if sort == "message_count":
        all_sessions.sort(key=lambda x: x["message_count"], reverse=rev)
    else:
        all_sessions.sort(key=lambda x: x.get(sort, ""), reverse=rev)

    # 分页
    total = len(all_sessions)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page
    page_sessions = all_sessions[start:end]

    return {
        "sessions": page_sessions,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    }


def delete_session(session_id: str) -> bool:
    """删除会话文件

    Returns:
        True 删除成功，False 会话不存在
    """
    path = _session_path(session_id)
    if not path.exists():
        return False
    with _lock:
        path.unlink()
    return True


def get_session_stats() -> dict:
    """聚合所有会话的统计信息

    Returns:
        {
            "total_sessions": int,
            "total_messages": int,
            "feedback_good": int,
            "feedback_bad": int,
            "satisfaction_rate": float,
            "handoff_count": int,
            "handoff_rate": float,
            "language_distribution": dict,
            "avg_response_time_ms": float,
            "sessions_today": int,
            "sessions_this_week": int,
        }
    """
    _ensure_dir()

    files = list(Path(CONVERSATIONS_DIR).glob("*.json"))

    total_messages = 0
    feedback_good = 0
    feedback_bad = 0
    handoff_count = 0
    sessions_today = 0
    sessions_this_week = 0
    language_counts: dict[str, int] = {}
    response_deltas: list[float] = []

    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=today_start.weekday())

    for f in files:
        try:
            with open(f, encoding="utf-8") as fh:
                s = json.load(fh)
        except (json.JSONDecodeError, OSError):
            continue

        msgs = s.get("messages", [])
        total_messages += len(msgs)

        # 反馈计数
        feedback = s.get("feedback", [])
        for fb in feedback:
            if fb.get("rating") == "good":
                feedback_good += 1
            elif fb.get("rating") == "bad":
                feedback_bad += 1

        # 转人工
        if s.get("status") == "human":
            handoff_count += 1

        # 时间统计
        try:
            created = datetime.fromisoformat(s["created_at"])
            if created >= today_start:
                sessions_today += 1
            if created >= week_start:
                sessions_this_week += 1
        except (ValueError, KeyError):
            pass

        # 语言分布
        lang = s.get("language", "")
        if lang:
            language_counts[lang] = language_counts.get(lang, 0) + 1
        else:
            # 从第一条用户消息中检测
            for msg in msgs:
                if msg["role"] == "user":
                    detected = detect_language(msg["content"])
                    if detected and detected != "unknown":
                        language_counts[detected] = language_counts.get(detected, 0) + 1
                    break

        # 平均响应时间
        for i in range(1, len(msgs)):
            if msgs[i - 1]["role"] == "user" and msgs[i]["role"] == "assistant":
                try:
                    t1 = datetime.fromisoformat(msgs[i - 1]["timestamp"])
                    t2 = datetime.fromisoformat(msgs[i]["timestamp"])
                    delta_ms = (t2 - t1).total_seconds() * 1000
                    if delta_ms > 0:
                        response_deltas.append(delta_ms)
                except (ValueError, KeyError):
                    continue

    total_sessions = len(files)
    total_feedback = feedback_good + feedback_bad
    satisfaction_rate = round(feedback_good / total_feedback * 100, 1) if total_feedback > 0 else 0.0
    handoff_rate = round(handoff_count / total_sessions * 100, 1) if total_sessions > 0 else 0.0
    avg_response_time_ms = round(sum(response_deltas) / len(response_deltas), 1) if response_deltas else 0.0

    return {
        "total_sessions": total_sessions,
        "total_messages": total_messages,
        "feedback_good": feedback_good,
        "feedback_bad": feedback_bad,
        "satisfaction_rate": satisfaction_rate,
        "handoff_count": handoff_count,
        "handoff_rate": handoff_rate,
        "language_distribution": dict(sorted(language_counts.items(), key=lambda x: -x[1])),
        "avg_response_time_ms": avg_response_time_ms,
        "sessions_today": sessions_today,
        "sessions_this_week": sessions_this_week,
    }
