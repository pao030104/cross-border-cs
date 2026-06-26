"""会话存储模块 — 单元测试

测试策略：通过 mock `CONVERSATIONS_DIR` 指向临时目录，不碰真实会话文件。
"""

import json
from unittest.mock import patch

import pytest


def _patch_storage(temp_dir):
    """快捷：mock storage 配置路径为临时目录"""
    return patch("core.storage.CONVERSATIONS_DIR", str(temp_dir))


class TestCreateSession:
    """创建会话"""

    def test_returns_id(self, temp_dir):
        from core.storage import create_session
        with _patch_storage(temp_dir):
            session_id = create_session()
            assert len(session_id) == 12  # uuid hex[:12]

    def test_creates_file(self, temp_dir):
        from core.storage import create_session
        with _patch_storage(temp_dir):
            session_id = create_session()
            file_path = temp_dir / f"{session_id}.json"
            assert file_path.exists()

    def test_initial_status_is_ai(self, temp_dir):
        from core.storage import create_session
        with _patch_storage(temp_dir):
            session_id = create_session()
            with open(temp_dir / f"{session_id}.json", encoding="utf-8") as f:
                session = json.load(f)
            assert session["status"] == "ai"


class TestAppendMessage:
    """追加消息"""

    def test_user_message(self, temp_dir):
        from core.storage import create_session, append_message, get_session
        with _patch_storage(temp_dir):
            sid = create_session()
            append_message(sid, "user", "我要退货")
            session = get_session(sid)
            assert len(session["messages"]) == 1
            assert session["messages"][0]["role"] == "user"
            assert session["messages"][0]["content"] == "我要退货"

    def test_assistant_message(self, temp_dir):
        from core.storage import create_session, append_message, get_session
        with _patch_storage(temp_dir):
            sid = create_session()
            append_message(sid, "assistant", "您好，请问有什么可以帮助您的？")
            session = get_session(sid)
            assert session["messages"][0]["role"] == "assistant"

    def test_multiple_messages(self, temp_dir):
        from core.storage import create_session, append_message, get_session
        with _patch_storage(temp_dir):
            sid = create_session()
            for _ in range(3):
                append_message(sid, "user", "test")
            assert len(get_session(sid)["messages"]) == 3

    def test_nonexistent_session_raises(self, temp_dir):
        from core.storage import append_message
        with _patch_storage(temp_dir):
            with pytest.raises(FileNotFoundError):
                append_message("nonexistent", "user", "test")


class TestListSessions:
    """会话列表"""

    def test_empty_directory(self, temp_dir):
        from core.storage import list_sessions
        with _patch_storage(temp_dir):
            result = list_sessions()
            assert result["total"] == 0
            assert result["sessions"] == []

    def test_multiple_sessions(self, temp_dir):
        from core.storage import create_session, list_sessions
        with _patch_storage(temp_dir):
            for _ in range(3):
                create_session()
            result = list_sessions()
            assert result["total"] == 3
            assert len(result["sessions"]) == 3

    def test_pagination(self, temp_dir):
        from core.storage import create_session, list_sessions
        with _patch_storage(temp_dir):
            for _ in range(5):
                create_session()
            page1 = list_sessions(page=1, per_page=2)
            assert len(page1["sessions"]) == 2
            assert page1["total"] == 5
            assert page1["total_pages"] == 3
            page3 = list_sessions(page=3, per_page=2)
            assert len(page3["sessions"]) == 1

    def test_status_filter(self, temp_dir):
        from core.storage import create_session, mark_handoff, list_sessions
        with _patch_storage(temp_dir):
            for _ in range(3):
                create_session()
            mark_handoff(create_session())  # 1 个转人工

            result = list_sessions(status="human")
            assert result["total"] == 1


class TestDeleteSession:
    """删除会话"""

    def test_delete_existing(self, temp_dir):
        from core.storage import create_session, delete_session, list_sessions
        with _patch_storage(temp_dir):
            sid1 = create_session()
            sid2 = create_session()
            assert delete_session(sid1) is True
            assert list_sessions()["total"] == 1

    def test_delete_nonexistent(self, temp_dir):
        from core.storage import delete_session
        with _patch_storage(temp_dir):
            assert delete_session("nonexistent") is False


class TestHandoff:
    """转人工"""

    def test_mark_handoff_changes_status(self, temp_dir):
        from core.storage import create_session, mark_handoff
        with _patch_storage(temp_dir):
            sid = create_session()
            mark_handoff(sid)
            with open(temp_dir / f"{sid}.json", encoding="utf-8") as f:
                session = json.load(f)
            assert session["status"] == "human"
            assert session["handoff_at"] is not None

    def test_get_status(self, temp_dir):
        from core.storage import create_session, mark_handoff, get_session_status
        with _patch_storage(temp_dir):
            sid = create_session()
            assert get_session_status(sid) == "ai"
            mark_handoff(sid)
            assert get_session_status(sid) == "human"

    def test_nonexistent_session_status(self, temp_dir):
        from core.storage import get_session_status
        with _patch_storage(temp_dir):
            assert get_session_status("nonexistent") == "unknown"


class TestFeedback:
    """用户评价"""

    def test_add_good_feedback(self, temp_dir):
        from core.storage import create_session, append_message, add_feedback, get_session
        with _patch_storage(temp_dir):
            sid = create_session()
            append_message(sid, "assistant", "回复内容")
            add_feedback(sid, 0, "good")
            assert get_session(sid)["feedback"][0]["rating"] == "good"

    def test_add_bad_feedback(self, temp_dir):
        from core.storage import create_session, append_message, add_feedback, get_session
        with _patch_storage(temp_dir):
            sid = create_session()
            append_message(sid, "assistant", "回复内容")
            add_feedback(sid, 0, "bad")
            assert get_session(sid)["feedback"][0]["rating"] == "bad"
