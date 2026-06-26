"""API 端点 — 集成测试（Mock LLM + MySQL + ChromaDB）

测试策略：
- 使用 conftest 提供的 `client` fixture（已 mock LLM/MySQL/ChromaDB）
- 存储操作使用临时目录，互不干扰
- 只测 HTTP 响应，不测 LLM 逻辑
"""

import json

import pytest


class TestHealth:
    """GET /health — 健康检查"""

    def test_health_returns_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "cross-border-cs"
        assert data["version"] == "6.0.0"


class TestChat:
    """POST /chat — SSE 流式聊天"""

    def test_with_message(self, client):
        resp = client.post("/chat", json={"message": "你好"})
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "text/event-stream; charset=utf-8"

        # 验证 SSE 事件流
        events = _parse_sse(resp.text)
        types = [e["type"] for e in events]
        assert "token" in types
        assert "done" in types

    def test_empty_message(self, client):
        resp = client.post("/chat", json={"message": ""})
        assert resp.status_code == 400
        assert resp.json()["error"] == "消息不能为空"

    def test_with_session_id(self, client):
        # 先用有效 session_id
        from core.storage import create_session
        sid = create_session()
        resp = client.post("/chat", json={"message": "你好", "session_id": sid})
        assert resp.status_code == 200

    def test_with_history(self, client):
        history = [{"role": "user", "content": "之前的对话"}]
        resp = client.post("/chat", json={"message": "你好", "history": history})
        assert resp.status_code == 200

    def test_nonexistent_session_falls_back(self, client):
        """不存在的 session_id -> 自动创建新会话（不报错）"""
        resp = client.post("/chat", json={
            "message": "你好",
            "session_id": "nonexistent12345",
        })
        assert resp.status_code == 200


class TestSessionCRUD:
    """会话管理 API"""

    def test_create_session(self, client):
        resp = client.post("/api/session")
        assert resp.status_code == 200
        assert "session_id" in resp.json()

    def test_get_session(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.get(f"/api/session/{sid}")
        assert resp.status_code == 200
        assert resp.json()["session_id"] == sid

    def test_get_nonexistent_session(self, client):
        resp = client.get("/api/session/nonexistent")
        assert resp.status_code == 404

    def test_list_sessions(self, client):
        from core.storage import create_session
        create_session()
        create_session()
        resp = client.get("/api/sessions")
        assert resp.status_code == 200
        assert resp.json()["total"] == 2

    def test_list_sessions_pagination(self, client):
        from core.storage import create_session
        for _ in range(5):
            create_session()
        resp = client.get("/api/sessions?page=1&per_page=2")
        data = resp.json()
        assert len(data["sessions"]) == 2
        assert data["total_pages"] == 3

    def test_list_sessions_filter(self, client):
        from core.storage import create_session, mark_handoff
        create_session()
        mark_handoff(create_session())
        resp = client.get("/api/sessions?status=human")
        assert resp.json()["total"] == 1

    def test_delete_session(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.delete(f"/api/session/{sid}")
        assert resp.status_code == 200

    def test_delete_nonexistent(self, client):
        resp = client.delete("/api/session/nonexistent")
        assert resp.status_code == 404

    def test_get_stats(self, client):
        from core.storage import create_session, append_message, add_feedback, mark_handoff
        sid = create_session()
        append_message(sid, "user", "hello")
        append_message(sid, "assistant", "hi")
        add_feedback(sid, 1, "good")
        mark_handoff(create_session())

        resp = client.get("/api/sessions/stats")
        data = resp.json()
        assert data["total_sessions"] >= 2
        assert data["feedback_good"] >= 1

    def test_get_session_status(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.get(f"/api/session/{sid}/status")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ai"


class TestHandoffAPI:
    """转人工 API"""

    def test_mark_handoff(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.post("/api/handoff", json={"session_id": sid})
        assert resp.status_code == 200
        assert resp.json()["status"] == "transferred"

    def test_mark_handoff_empty_session_id(self, client):
        resp = client.post("/api/handoff", json={"session_id": ""})
        assert resp.status_code == 400

    def test_mark_handoff_nonexistent(self, client):
        resp = client.post("/api/handoff", json={"session_id": "nonexistent"})
        assert resp.status_code == 404

    def test_list_handoff_sessions(self, client):
        from core.storage import create_session, mark_handoff
        mark_handoff(create_session())
        resp = client.get("/api/handoff/sessions")
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

    def test_agent_reply(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.post(f"/api/session/{sid}/reply", json={"message": "已为您处理"})
        assert resp.status_code == 200

    def test_agent_reply_empty_message(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.post(f"/api/session/{sid}/reply", json={"message": ""})
        assert resp.status_code == 400


class TestFeedbackAPI:
    """反馈 API"""

    def test_good_feedback(self, client):
        from core.storage import create_session, append_message
        sid = create_session()
        append_message(sid, "assistant", "回复")
        resp = client.post("/api/feedback", json={
            "session_id": sid, "msg_index": 0, "rating": "good"
        })
        assert resp.status_code == 200

    def test_bad_feedback(self, client):
        from core.storage import create_session, append_message
        sid = create_session()
        append_message(sid, "assistant", "回复")
        resp = client.post("/api/feedback", json={
            "session_id": sid, "msg_index": 0, "rating": "bad"
        })
        assert resp.status_code == 200

    def test_invalid_rating(self, client):
        from core.storage import create_session
        sid = create_session()
        resp = client.post("/api/feedback", json={
            "session_id": sid, "msg_index": 0, "rating": "invalid"
        })
        assert resp.status_code == 400

    def test_nonexistent_session(self, client):
        resp = client.post("/api/feedback", json={
            "session_id": "nonexistent", "msg_index": 0, "rating": "good"
        })
        assert resp.status_code == 404


class TestKnowledgeAPI:
    """知识库管理 API（仅 JSON CRUD，ChromaDB 已 mock）"""

    def test_list_knowledge(self, client):
        resp = client.get("/api/knowledge")
        assert resp.status_code == 200

    def test_get_knowledge_not_found(self, client):
        resp = client.get("/api/knowledge/nonexistent")
        assert resp.status_code == 404

    @pytest.mark.skip(reason="需要 mock KNOWLEDGE_BASE_FILE 指向临时文件")
    def test_create_knowledge(self, client):
        resp = client.post("/api/knowledge", json={
            "category": "return", "title": "测试规则", "content": "测试内容",
        })
        assert resp.status_code == 200


# ─── 辅助 ────────────────────────────────────────────────


def _parse_sse(text: str) -> list[dict]:
    """解析 SSE 文本为事件列表"""
    events = []
    for line in text.strip().split("\n"):
        if line.startswith("data: "):
            try:
                events.append(json.loads(line[6:]))
            except json.JSONDecodeError:
                continue
    return events
