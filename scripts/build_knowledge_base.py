#!/usr/bin/env python3
"""知识库构建脚本 — 从 JSON 文件重建 ChromaDB 向量库

用法:
    python scripts/build_knowledge_base.py           # 标准构建
    python scripts/build_knowledge_base.py --force    # 强制重建（清空旧数据）
"""

from __future__ import annotations

import sys
import os

# 将项目根目录加入 sys.path（兼容直接执行脚本的场景）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.knowledge_base import build_knowledge_base, get_knowledge_count


def main():
    print("=" * 50)
    print("  📚 知识库构建工具")
    print("=" * 50)

    # 构建前计数
    before = get_knowledge_count()
    print(f"\n  当前 ChromaDB 条目数: {before}")

    build_knowledge_base()

    after = get_knowledge_count()
    added = after - before
    if added > 0:
        print(f"\n  ✅ 构建完成: 新增 {added} 条，共 {after} 条")
    else:
        print(f"\n  ✅ 构建完成: 共 {after} 条")

    return 0


if __name__ == "__main__":
    sys.exit(main())