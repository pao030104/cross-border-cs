"""对话记录存储 — JSON 文件，每个会话一条记录"""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from config import CONVERSATIONS_DIR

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


def list_sessions(limit: int = 20) -> list[dict]:
    """列出最近会话"""
    _ensure_dir()
    files = sorted(
        Path(CONVERSATIONS_DIR).glob("*.json"),
        key=os.path.getmtime,
        reverse=True,
    )[:limit]

    sessions = []
    for f in files:
        with open(f, encoding="utf-8") as fh:
            s = json.load(fh)
            sessions.append({
                "session_id": s["session_id"],
                "created_at": s["created_at"],
                "message_count": len(s["messages"]),
                "feedback_count": len(s["feedback"]),
                "status": s.get("status", "ai"),
            })
    return sessions
