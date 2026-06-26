# -*- coding: utf-8 -*-
"""跨境电商客服系统 压力测试脚本"""
import asyncio
import json
import sys
import time
import httpx

# Windows 控制台编码修复
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://localhost:8000"
PASS = 0
FAIL = 0
RESULTS = []


def log(name, status, detail=""):
    global PASS, FAIL
    if status == "PASS":
        PASS += 1
        mark = "OK"
    else:
        FAIL += 1
        mark = "FAIL"
    msg = f"  [{mark}] {name}"
    if detail:
        msg += f"  -> {detail}"
    print(msg)


async def parse_sse(response):
    """解析 SSE 响应，提取完整回复和元信息"""
    full_reply = ""
    meta = {}
    async for line in response.aiter_lines():
        if not line.startswith("data: "):
            continue
        chunk = line[6:]
        if chunk.strip() == "[DONE]":
            break
        try:
            event = json.loads(chunk)
        except json.JSONDecodeError:
            continue
        t = event.get("type")
        d = event.get("data", {})
        if t == "token":
            full_reply += d
        elif t == "token_clear":
            full_reply = d
        elif t == "metadata":
            meta = d if isinstance(d, dict) else {}
        elif t == "error":
            meta["error"] = d if isinstance(d, str) else str(d)
        elif t == "handoff":
            meta["handoff"] = True
    return full_reply, meta


async def test_chat(name, payload, expect_lang=None, expect_keywords=None, expect_status=200, timeout=30):
    """发送聊天消息并验证回复（SSE 版本）"""
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            start = time.monotonic()
            resp = await c.post(f"{BASE}/chat", json=payload)
            elapsed = int((time.monotonic() - start) * 1000)

            if resp.status_code != expect_status:
                log(name, "FAIL", f"期望 HTTP {expect_status}，实际 {resp.status_code}")
                return None

            if expect_status != 200:
                log(name, "PASS", f"HTTP {resp.status_code} (符合预期)")
                return None

            # 解析 SSE 流
            reply, meta = await parse_sse(resp)
            lang = meta.get("language", "")
            latency = meta.get("latency_ms", 0)
            error = meta.get("error", "")

            issues = []
            if error:
                issues.append(f"服务端错误: {error}")
            if expect_lang and lang != expect_lang:
                issues.append(f"语言应为 {expect_lang}，实际为 {lang}")
            if expect_keywords:
                for kw in expect_keywords:
                    if kw not in reply:
                        issues.append(f"回复应包含「{kw}」")
            if latency > 60000:
                issues.append(f"延迟过高: {latency}ms")
            if not reply and not error:
                issues.append("回复为空")

            if issues:
                log(name, "FAIL", f"[{elapsed}ms] {'; '.join(issues)}")
                return None
            else:
                log(name, "PASS", f"[{elapsed}ms] lang={lang} latency={latency}ms")
                return {"reply": reply, "language": lang, "latency_ms": latency, "meta": meta}
    except httpx.TimeoutException:
        log(name, "FAIL", "请求超时")
        return None
    except Exception as e:
        log(name, "FAIL", str(e))
        return None


async def test_api_get(path, expected=200):
    """测试 GET API 端点"""
    name = f"GET {path}"
    try:
        async with httpx.AsyncClient() as c:
            resp = await c.get(f"{BASE}{path}")
            log(name, "PASS" if resp.status_code == expected else "FAIL",
                f"HTTP {resp.status_code}")
            return resp
    except Exception as e:
        log(name, "FAIL", str(e))
        return None


async def test_api_post(path, data, expected=200):
    """测试 POST API 端点"""
    name = f"POST {path}"
    try:
        async with httpx.AsyncClient() as c:
            resp = await c.post(f"{BASE}{path}", json=data)
            log(name, "PASS" if resp.status_code == expected else "FAIL",
                f"HTTP {resp.status_code}")
            return resp
    except Exception as e:
        log(name, "FAIL", str(e))
        return None


async def test_handoff():
    """测试转人工链路"""
    print("\n  -- 转人工链路 --")
    result = await test_chat("起诉威胁触发转人工",
        {"message": "我要起诉你们，你们卖假货，我已经找律师了"},
        timeout=60)
    if result and result["meta"].get("handoff"):
        log("转人工标记", "PASS", "回复包含 handoff 标记")
    else:
        log("转人工标记", "FAIL", "未触发转人工")

    # 获取待人工处理的会话
    resp = await test_api_get("/api/handoff/sessions")
    if resp:
        sessions = resp.json()
        log(f"待处理会话数", "PASS" if len(sessions) > 0 else "FAIL",
            f"{len(sessions)} 个" if sessions else "无待处理会话")


async def test_parallel_chat():
    """并发压力测试"""
    print("\n  -- 并发压力 --")
    messages = [
        "Hello, I want to check my order",
        "我的订单什么时候到？",
        "Donde esta mi paquete?",
        "chu wen no jokyo wo kakunin shitai desu",
        "I need a refund please",
        "这个产品有质量问题，我要退货",
    ]
    start = time.monotonic()
    tasks = [test_chat(f"并发 #{i+1}", {"message": msg}) for i, msg in enumerate(messages)]
    results = await asyncio.gather(*tasks)
    elapsed = int((time.monotonic() - start) * 1000)
    success = sum(1 for r in results if r is not None)
    log(f"并发 {len(messages)} 条请求", "PASS" if success >= 4 else "FAIL",
        f"成功 {success}/{len(messages)}，总耗时 {elapsed}ms")


async def test_edge_cases():
    """边界情况测试"""
    print("\n  -- 边界情况 --")

    await test_chat("空消息", {"message": ""}, expect_status=400, timeout=10)

    await test_chat("纯 Emoji", {"message": "😀🎉🚀💯🔥"}, timeout=30)

    await test_chat("特殊字符",
        {"message": "<script>alert(1)</script>\n```sql\nDROP TABLE users;\n```"},
        timeout=30)

    # 超长消息
    long_text = "Hello, " + "this is a test. " * 200  # ~3000 chars
    await test_chat("超长消息(~3000字符)", {"message": long_text}, timeout=60)

    await test_api_get("/api/session/nonexistent123", expected=404)


async def test_api_endpoints():
    """测试各 API 端点"""
    print("\n  -- API 端点 --")
    await test_api_get("/api/sessions?page=1&per_page=5")
    await test_api_get("/api/sessions/stats")
    await test_api_get("/api/knowledge?page=1&per_page=5")
    await test_api_get("/api/knowledge?search=tui kuan")
    await test_api_get("/api/handoff/sessions")


async def test_kb_crud():
    """知识库 CRUD"""
    print("\n  -- 知识库 CRUD --")
    async with httpx.AsyncClient() as c:
        # Create
        resp = await c.post(f"{BASE}/api/knowledge",
            json={"category": "general", "language": "zh",
                  "title": "Ya Li Ce Shi Gui Ze",
                  "content": "Zhe shi yi tiao ya li ce shi chuang jian de gui ze"})
        if resp.status_code == 200:
            eid = resp.json()["id"]
            log(f"创建规则 {eid}", "PASS")

            resp = await c.get(f"{BASE}/api/knowledge/{eid}")
            log(f"读取规则 {eid}", "PASS" if resp.status_code == 200 else "FAIL")

            resp = await c.put(f"{BASE}/api/knowledge/{eid}",
                json={"title": "Ya Li Ce Shi (Yi Geng Xin)"})
            log(f"更新规则 {eid}", "PASS" if resp.status_code == 200 else "FAIL")

            resp = await c.delete(f"{BASE}/api/knowledge/{eid}")
            log(f"删除规则 {eid}", "PASS" if resp.status_code == 200 else "FAIL")

            resp = await c.get(f"{BASE}/api/knowledge/{eid}")
            log(f"确认已删除", "PASS" if resp.status_code == 404 else "FAIL")
        else:
            log("知识库 CRUD", "FAIL", f"创建失败: HTTP {resp.status_code}")


async def test_high_concurrency():
    """高强度并发"""
    print("\n  -- 高强度并发 (15 轮) --")
    start = time.monotonic()
    tasks = []
    for i in range(15):
        tasks.append(test_chat(f"轮次 #{i+1}",
            {"message": f"Test message number {i+1}, please respond in English"},
            timeout=60))
    results = await asyncio.gather(*tasks)
    elapsed = int((time.monotonic() - start) * 1000)
    success = sum(1 for r in results if r is not None)
    valid = [r["latency_ms"] for r in results if r and "latency_ms" in r]
    avg_latency = sum(valid) / len(valid) if valid else 0
    log(f"15 轮连续请求", "PASS" if success >= 12 else "FAIL",
        f"成功 {success}/15，平均延迟 {avg_latency:.0f}ms，总耗时 {elapsed}ms")


async def test_multi_language():
    """多语言准确性"""
    print("\n  -- 多语言准确性 --")
    tests = [
        ("中文", "你好，我想查询我的订单", "zh", ["订单"]),
        ("English", "Hello, where is my package?", "en", ["order", "package"]),
        ("Espanol", "Hola, donde esta mi paquete?", "es", ["paquete"]),
        ("Francais", "Bonjour, je veux verifier ma commande", "fr", ["commande"]),
    ]
    for name, msg, lang, keywords in tests:
        await test_chat(name, {"message": msg, "use_rag": False},
                       expect_lang=lang, expect_keywords=keywords, timeout=30)


async def test_session_flow():
    """完整会话流程"""
    print("\n  -- 会话流程 --")
    # 创建会话
    resp = await test_api_post("/api/session", {})
    if not resp:
        return
    sid = resp.json()["session_id"]
    log(f"创建会话 {sid}", "PASS")

    # 发送消息
    await test_chat(f"会话消息", {"message": "Hello", "session_id": sid}, timeout=30)

    # 获取会话
    resp = await test_api_get(f"/api/session/{sid}")
    if resp:
        s = resp.json()
        msgs = len(s.get("messages", []))
        log(f"会话消息数", "PASS" if msgs > 0 else "FAIL", f"{msgs} 条消息")

    # 反馈
    await test_api_post("/api/feedback", {"session_id": sid, "msg_index": 0, "rating": "good"})

    # 状态
    await test_api_get(f"/api/session/{sid}/status")


async def main():
    print("=" * 60)
    print("  Cross-Border CS System - Pressure Test Report")
    print(f"  Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Target: {BASE}")
    print("=" * 60)

    await test_multi_language()
    await test_edge_cases()
    await test_handoff()
    await test_kb_crud()
    await test_api_endpoints()
    await test_session_flow()
    await test_parallel_chat()
    await test_high_concurrency()

    total = PASS + FAIL
    rate = PASS / total * 100 if total > 0 else 0
    print("\n" + "=" * 60)
    print(f"  Report")
    print(f"  {'=' * 50}")
    print(f"  Total:  {total}")
    print(f"  Passed: {PASS}")
    print(f"  Failed: {FAIL}")
    print(f"  Rate:   {rate:.1f}% ({PASS}/{total})")

    if FAIL > 0:
        print(f"\n  Failures:")
        for name, status, detail in RESULTS:
            if status == "FAIL":
                print(f"    FAIL {name}")
                if detail:
                    print(f"       -> {detail}")
    print("=" * 60)
    return PASS, FAIL


if __name__ == "__main__":
    asyncio.run(main())
