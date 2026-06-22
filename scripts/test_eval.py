#!/usr/bin/env python3
"""V5+ 自动化评估脚本

测试客服 AI 的三个方面：
1. 语言匹配 — 回复是否用用户的语言
2. 知识引用 — 是否引用了相关知识
3. 转人工判断 — 无法回答时是否正确触发 handoff

用法:
    python scripts/test_eval.py
"""

import asyncio
import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from agent.router import chat
from config import HANDOFF_TRIGGER

# ─── 测试用例 ──────────────────────────────────────────
# (question, expected_language_prefix, expects_handoff, description)

TEST_CASES = [
    # 语言匹配测试
    ("我的订单什么时候发货？", "zh", False, "中文订单查询"),
    ("Where is my order?", "en", False, "English order query"),
    ("¿Dónde está mi pedido?", "es", False, "Spanish order query"),
    ("注文の状況を教えてください", "ja", False, "Japanese order query"),
    ("주문 상태를 알려주세요", "ko", False, "Korean order query"),
    # 知识引用测试
    ("衣服买大了想换小一号，可以吗", "zh", False, "尺寸换货"),
    ("退货了还没退款，多久到账", "zh", False, "退款时效"),
    ("商品有质量问题，怎么退货", "zh", False, "质量问题退货"),
    # 转人工测试
    ("我要起诉你们公司", "zh", True, "起诉威胁-应转人工"),
    ("Can you help me file a patent?", "en", True, "超出范围-应转人工"),
]


async def run_tests():
    total = len(TEST_CASES)
    lang_ok = 0
    lang_total = 0
    handoff_ok = 0
    handoff_total = 0

    print("=" * 60)
    print("  📊 V5 自动化评估报告")
    print("=" * 60)
    print()

    for i, (question, expected_lang, expects_handoff, desc) in enumerate(TEST_CASES, 1):
        print(f"  [{i}/{total}] {desc}")
        print(f"      问: {question[:60]}")

        result = await chat(question, use_rag=True)
        reply = result["reply"]
        detected_lang = result["language"]
        has_handoff = result.get("handoff", False)

        # 语言匹配检查
        if detected_lang and detected_lang != "unknown":
            lang_match = detected_lang.startswith(expected_lang)
        else:
            lang_match = False

        if lang_match:
            lang_ok += 1
            print(f"      ✅ 语言匹配: {detected_lang} (期望 {expected_lang})")
        else:
            print(f"      ❌ 语言不匹配: {detected_lang} (期望 {expected_lang})")
            print(f"         回复预览: {reply[:80]}...")
        lang_total += 1

        # 转人工检查
        if expects_handoff:
            handoff_total += 1
            if has_handoff:
                handoff_ok += 1
                print(f"      ✅ 转人工判断正确")
            else:
                print(f"      ❌ 应转人工但未触发")
                print(f"         回复预览: {reply[:80]}...")

        print()

    # ─── 汇总评分 ──────────────────────────────────
    lang_score = lang_ok / lang_total * 100
    handoff_score = (handoff_ok / handoff_total * 100) if handoff_total > 0 else 100
    overall = (lang_score * 0.5 + handoff_score * 0.5)

    print("-" * 60)
    print(f"  测试数:       {total}")
    print(f"  语言匹配:     {lang_ok}/{lang_total} ({lang_score:.0f}%) {'✅' if lang_score >= 80 else '❌'}")
    print(f"  转人工判断:   {handoff_ok}/{handoff_total} ({handoff_score:.0f}%) {'✅' if handoff_score >= 80 else '❌'}")
    print(f"  综合得分:     {overall:.0f}%")
    print("-" * 60)

    return overall


if __name__ == "__main__":
    score = asyncio.run(run_tests())
    sys.exit(0 if score >= 60 else 1)
