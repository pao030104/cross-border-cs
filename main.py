#!/usr/bin/env python3
"""V4 — 跨境电商多语言售后客服 Web 服务

用法:
    python main.py                  # 启动 Web 服务 (localhost:8000)
    python main.py --port 8080      # 指定端口
    python main.py --reload         # 热重载开发
    python main.py --cli            # CLI 模式（V1/V2/V3 兼容）
    python main.py --cli --session <id>  # 恢复历史会话
    python main.py --cli --history       # 查看最近会话
"""

from __future__ import annotations

import json
import sys

# Windows 终端 UTF-8 兼容
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import argparse
from contextlib import asynccontextmanager
from pathlib import Path

from config import SERVER_HOST, SERVER_PORT

# ─── FastAPI / SSE ──────────────────────────────────────

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from core.storage import create_session, append_message, add_feedback, get_session, list_sessions, mark_handoff, get_session_status


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"  🌐 跨境电商多语言售后客服  V4")
    print(f"  ───────────────────────────────")
    count = _get_kb_count()
    print(f"  📚 知识库: {count} 条规则")
    print(f"  🔧 工具:   订单 / 物流 / 退款")
    print(f"  🚀 服务地址: http://localhost:{SERVER_PORT}")
    print(f"  ───────────────────────────────")
    print()
    yield


app = FastAPI(title="跨境电商多语言售后客服", version="4.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_kb_count() -> int:
    try:
        from core.knowledge_base import get_knowledge_count
        return get_knowledge_count()
    except Exception:
        return 0


# ─── 页面路由 ───────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = Path("templates/chat.html")
    if not html_path.exists():
        return HTMLResponse("<h1>chat.html not found</h1>", status_code=404)
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


# ─── SSE 聊天 ───────────────────────────────────────────

@app.post("/chat")
async def chat_endpoint(request: Request):
    body = await request.json()
    user_msg = body.get("message", "").strip()
    session_id = body.get("session_id", "")
    history = body.get("history", [])

    if not user_msg:
        return JSONResponse({"error": "消息不能为空"}, status_code=400)

    # 记录用户消息
    if session_id:
        try:
            append_message(session_id, "user", user_msg)
        except FileNotFoundError:
            session_id = ""

    # 没有 session 就新建
    if not session_id:
        session_id = create_session()

    from agent.router import chat_stream

    async def event_generator():
        collected_tokens: list[str] = []
        async for event in chat_stream(user_msg, history, use_rag=True):
            if await request.is_disconnected():
                break

            # 收集 token 以保存完整的 assistant 回复
            if event["type"] == "token":
                collected_tokens.append(event["data"])
            elif event["type"] == "token_clear":
                # 转人工场景：用清理后的完整回复替代收集的 tokens
                collected_tokens = [event["data"]]
                yield f"event: token_clear\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                continue

            yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"

            if event["type"] == "done":
                # 保存 assistant 回复到会话
                full_reply = "".join(collected_tokens)
                if full_reply:
                    try:
                        append_message(session_id, "assistant", full_reply)
                    except Exception:
                        pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ─── 会话管理 API ──────────────────────────────────────

@app.post("/api/session")
async def api_create_session():
    session_id = create_session()
    return {"session_id": session_id}


@app.get("/api/sessions")
async def api_list_sessions(limit: int = 20):
    return list_sessions(limit)


@app.get("/api/session/{session_id}")
async def api_get_session(session_id: str):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session


@app.post("/api/handoff")
async def api_handoff(body: dict):
    """将会话标记为转人工"""
    session_id = body.get("session_id", "")
    if not session_id:
        return JSONResponse({"error": "session_id 不能为空"}, status_code=400)
    session = mark_handoff(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"ok": True, "status": "transferred", "handoff_at": session.get("handoff_at")}


@app.get("/api/session/{session_id}/status")
async def api_session_status(session_id: str):
    """查询会话状态: ai / human / unknown"""
    status = get_session_status(session_id)
    return {"session_id": session_id, "status": status}


@app.post("/api/feedback")
async def api_feedback(body: dict):
    session_id = body.get("session_id", "")
    msg_index = body.get("msg_index", -1)
    rating = body.get("rating", "")
    if not session_id or msg_index < 0 or rating not in ("good", "bad"):
        return JSONResponse({"error": "参数无效"}, status_code=400)
    try:
        add_feedback(session_id, msg_index, rating)
        return {"ok": True}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="会话不存在")


# ─── CLI 模式（V1/V2/V3 兼容） ────────────────────────

from agent.router import chat_sync
from core.language import language_name as lang_name_func


def print_header():
    print()
    print("=" * 60)
    print("  🌐 跨境电商多语言售后客服  V4 (CLI 模式)")
    print("=" * 60)
    print("  输入你的问题（多语言支持）")
    print("  输入 /help  查看命令列表")
    print("  输入 /quit  退出")
    print("=" * 60)
    print()


def print_help():
    print()
    print("  /help     — 显示此帮助")
    print("  /quit     — 退出程序")
    print("  /new      — 开启新会话")
    print("  /session  — 显示当前会话 ID")
    print("  /history  — 显示最近会话列表")
    print("  👍        — 对上一条回复点赞")
    print("  👎        — 对上一条回复点踩")
    print()


def cli_main():
    parser = argparse.ArgumentParser(description="跨境电商多语言售后客服 CLI")
    parser.add_argument("--session", help="恢复指定会话 ID")
    parser.add_argument("--history", action="store_true", help="查看最近会话")
    args, _ = parser.parse_known_args()

    if args.history:
        sessions = list_sessions()
        if not sessions:
            print("暂无会话记录。")
            return
        print(f"\n最近 {len(sessions)} 个会话：")
        print(f"{'ID':<14} {'时间':<26} {'消息数':<8} 反馈")
        print("-" * 60)
        for s in sessions:
            print(f"{s['session_id']:<14} {s['created_at']:<26} {s['message_count']:<8} {s['feedback_count']}")
        return

    session_id = args.session
    history = []
    if session_id:
        session = get_session(session_id)
        if not session:
            print(f"会话 {session_id} 不存在！")
            sys.exit(1)
        history = session["messages"]
        print(f"\n已恢复会话: {session_id} ({len(history)} 条历史消息)")
    else:
        session_id = create_session()

    print_header()
    print(f"  当前会话: {session_id}\n")

    while True:
        try:
            user_input = input("  🧑  ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_input:
            continue

        if user_input.startswith("/"):
            cmd = user_input.lower()
            if cmd == "/quit":
                break
            elif cmd == "/help":
                print_help()
                continue
            elif cmd == "/new":
                session_id = create_session()
                history = []
                print(f"\n  ✅ 新会话已创建: {session_id}\n")
                continue
            elif cmd == "/session":
                print(f"\n  📋 当前会话: {session_id}\n")
                continue
            elif cmd == "/history":
                sessions = list_sessions()
                print(f"\n最近 {len(sessions)} 个会话：")
                for s in sessions:
                    print(f"  {s['session_id']}  ({s['message_count']} 条消息)")
                print()
                continue
            else:
                print(f"  未知命令: {user_input}（输入 /help 查看帮助）\n")
                continue

        if user_input in ("👍", "👎"):
            if not history:
                print("  还没有消息可以评价。\n")
                continue
            rating = "good" if user_input == "👍" else "bad"
            last_assistant_idx = -1
            for i in range(len(history) - 1, -1, -1):
                if history[i]["role"] == "assistant":
                    last_assistant_idx = i
                    break
            if last_assistant_idx >= 0:
                add_feedback(session_id, last_assistant_idx, rating)
                print(f"  ✅ 已记录评价: {'👍' if rating == 'good' else '👎'}\n")
            else:
                print("  暂无回复可评价。\n")
            continue

        append_message(session_id, "user", user_input)

        openai_history = [
            {"role": m["role"], "content": m["content"]}
            for m in history
        ]

        print(f"  🤖  ", end="", flush=True)
        result = chat_sync(user_input, openai_history, use_rag=True)

        reply = result["reply"]
        lang = result["language"]
        lang_name = lang_name_func(lang)
        latency = result["latency_ms"]

        print(f"{reply}")

        rag = result.get("rag_sources")
        if rag:
            sources = "  📚 参考: " + " | ".join(f"{s['title']}" for s in rag)
            print(f"     {sources}")

        tool_calls = result.get("tool_calls")
        if tool_calls:
            for tc in tool_calls:
                print(f"     🔧 {tc['tool_name']} → 已查询")
            print(f"     ── 🌐 {lang_name}  ⏱ {latency}ms (含工具调用)\n")
        else:
            print(f"     ── 🌐 {lang_name}  ⏱ {latency}ms\n")

        append_message(session_id, "assistant", reply)
        history.append({"role": "user", "content": user_input})
        history.append({"role": "assistant", "content": reply})

    print("\n  👋 感谢使用，再见！\n")


# ─── 启动入口 ───────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="跨境电商多语言售后客服")
    parser.add_argument("--cli", action="store_true", help="CLI 模式")
    parser.add_argument("--port", type=int, default=SERVER_PORT, help="Web 端口")
    parser.add_argument("--reload", action="store_true", help="热重载开发")
    parser.add_argument("--session", help="(CLI) 恢复指定会话 ID")
    parser.add_argument("--history", action="store_true", help="(CLI) 查看最近会话")
    args = parser.parse_args()

    if args.cli:
        cli_main()
        return

    import uvicorn
    uvicorn.run(
        "main:app",
        host=SERVER_HOST,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
