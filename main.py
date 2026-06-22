#!/usr/bin/env python3
"""V1 — 跨境电商多语言售后客服 CLI 原型

用法:
    python main.py                  # 启动对话
    python main.py --session <id>   # 恢复历史会话
    python main.py --history        # 查看最近会话
"""

import sys

# Windows 终端 UTF-8 兼容
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import argparse

from agent.router import chat_sync
from core.language import language_name
from core.storage import create_session, append_message, add_feedback, get_session, list_sessions


def print_header():
    print()
    print("=" * 60)
    print("  🌐 跨境电商多语言售后客服  V1")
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


def main():
    parser = argparse.ArgumentParser(description="跨境电商多语言售后客服")
    parser.add_argument("--session", help="恢复指定会话 ID")
    parser.add_argument("--history", action="store_true", help="查看最近会话")
    args = parser.parse_args()

    # 查看历史模式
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

    # 恢复会话或创建新会话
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

    # 对话主循环
    last_msg_index = len(history)

    while True:
        try:
            user_input = input("  🧑  ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_input:
            continue

        # 命令处理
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
                last_msg_index = 0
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

        # 反馈处理
        if user_input in ("👍", "👎"):
            if not history:
                print("  还没有消息可以评价。\n")
                continue
            rating = "good" if user_input == "👍" else "bad"
            # 找到最后一条 assistant 消息的索引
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

        # ─── 正常消息处理 ─────────────────────────
        # 先记录用户消息
        append_message(session_id, "user", user_input)

        # 构建 OpenAI 格式的 history（去掉 system prompt）
        openai_history = [
            {"role": m["role"], "content": m["content"]}
            for m in history
        ]

        print(f"  🤖  ", end="", flush=True)

        result = chat_sync(user_input, openai_history, use_rag=True)

        reply = result["reply"]
        lang = result["language"]
        lang_name = result["language_name"]
        latency = result["latency_ms"]

        # 显示回复
        print(f"{reply}")

        # 显示 RAG 来源
        rag = result.get("rag_sources")
        if rag:
            sources = "  📚 参考: " + " | ".join(f"{s['title']}" for s in rag)
            print(f"     {sources}")

        # 显示工具调用
        tool_calls = result.get("tool_calls")
        if tool_calls:
            for tc in tool_calls:
                print(f"     🔧 {tc['tool_name']} → 已查询")
            print(f"     ── 🌐 {lang_name}  ⏱ {latency}ms (含工具调用)\n")
        else:
            print(f"     ── 🌐 {lang_name}  ⏱ {latency}ms\n")

        # 记录 assistant 回复
        append_message(session_id, "assistant", reply)
        last_msg_index = len(history) + 1  # 用户 + assistant 各一条

        # 更新内存中的 history
        history.append({"role": "user", "content": user_input})
        history.append({"role": "assistant", "content": reply})

    print("\n  👋 感谢使用，再见！\n")


if __name__ == "__main__":
    main()
