"""知识库管理 — 从 JSON 构建 ChromaDB 向量库"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from config import CHROMA_DIR, KNOWLEDGE_BASE_FILE

# 集合名称
COLLECTION_NAME = "after_sales_kb"
_client: chromadb.PersistentClient | None = None


def _get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_DIR)
    return _client


def _get_collection():
    """获取或创建集合"""
    client = _get_client()
    try:
        return client.get_collection(COLLECTION_NAME, embedding_function=DefaultEmbeddingFunction())
    except ValueError:
        return client.create_collection(COLLECTION_NAME, embedding_function=DefaultEmbeddingFunction())


def build_knowledge_base():
    """从 knowledge_base.json 构建/重建向量库"""
    if not Path(KNOWLEDGE_BASE_FILE).exists():
        print(f"[知识库] 文件不存在: {KNOWLEDGE_BASE_FILE}")
        return

    with open(KNOWLEDGE_BASE_FILE, encoding="utf-8") as f:
        entries: list[dict[str, Any]] = json.load(f)

    client = _get_client()

    # 删除旧集合重新创建
    for name in [COLLECTION_NAME]:
        try:
            client.delete_collection(name)
        except (ValueError, chromadb.errors.NotFoundError):
            pass

    collection = client.create_collection(COLLECTION_NAME, embedding_function=DefaultEmbeddingFunction())

    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict[str, str]] = []

    for entry in entries:
        # 用 title + content 作为检索文本，提高命中率
        doc_text = f"{entry['title']}：{entry['content']}"
        ids.append(entry["id"])
        documents.append(doc_text)
        metadatas.append({
            "category": entry["category"],
            "language": entry["language"],
            "title": entry["title"],
        })

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
    )

    # 刷新 retriever 缓存
    from core.retriever import reload_collection
    reload_collection()

    print(f"[知识库] 构建完成: {len(entries)} 条规则, 维度 384")


def get_knowledge_count() -> int:
    """返回知识库中的规则数量"""
    client = _get_client()
    try:
        col = client.get_collection(COLLECTION_NAME)
        return col.count()
    except ValueError:
        return 0


# ─── V6+ CRUD 操作 ────────────────────────────────────────


def get_all_entries() -> list[dict]:
    """从 JSON 文件读取所有知识库条目"""
    if not Path(KNOWLEDGE_BASE_FILE).exists():
        return []
    with open(KNOWLEDGE_BASE_FILE, encoding="utf-8") as f:
        return json.load(f)


def list_entries(
    page: int = 1,
    per_page: int = 50,
    category: str = "all",
    search: str = "",
) -> dict:
    """列出知识库条目，支持分页、分类筛选和文本搜索"""
    entries = get_all_entries()

    # 分类计数（在筛选之前）
    category_counts: dict[str, int] = {}
    for e in entries:
        cat = e.get("category", "other")
        category_counts[cat] = category_counts.get(cat, 0) + 1

    # 分类筛选
    if category != "all":
        entries = [e for e in entries if e.get("category") == category]

    # 文本搜索（标题 + 内容）
    if search:
        q = search.lower()
        entries = [
            e for e in entries
            if q in e.get("title", "").lower()
            or q in e.get("content", "").lower()
        ]

    total = len(entries)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page

    return {
        "entries": entries[start:end],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "category_counts": dict(sorted(category_counts.items())),
    }


def get_entry(entry_id: str) -> dict | None:
    """获取单条知识库条目"""
    entries = get_all_entries()
    for e in entries:
        if e["id"] == entry_id:
            return e
    return None


def create_entry(data: dict) -> str:
    """创建新知识库条目，自动重建向量库"""
    entries = get_all_entries()
    entry_id = _generate_id(data.get("category", "general"), entries)

    entry = {
        "id": entry_id,
        "category": data["category"],
        "language": data.get("language", "zh"),
        "title": data["title"],
        "content": data["content"],
    }
    entries.append(entry)
    _write_entries(entries)
    build_knowledge_base()
    return entry_id


def update_entry(entry_id: str, data: dict) -> bool:
    """更新知识库条目，自动重建向量库"""
    entries = get_all_entries()
    found = False
    for e in entries:
        if e["id"] == entry_id:
            for key in ("category", "language", "title", "content"):
                if key in data:
                    e[key] = data[key]
            found = True
            break
    if not found:
        return False
    _write_entries(entries)
    build_knowledge_base()
    return True


def delete_entry(entry_id: str) -> bool:
    """删除知识库条目，自动重建向量库"""
    entries = get_all_entries()
    new_entries = [e for e in entries if e["id"] != entry_id]
    if len(new_entries) == len(entries):
        return False
    _write_entries(new_entries)
    build_knowledge_base()
    return True


def _generate_id(category: str, entries: list[dict]) -> str:
    """生成自增 ID，如 return-014, shipping-013"""
    prefix = category.lower().replace(" ", "_")
    existing = [e for e in entries if e["id"].startswith(prefix)]
    if not existing:
        return f"{prefix}-001"
    max_num = max(int(e["id"].split("-")[-1]) for e in existing)
    return f"{prefix}-{max_num + 1:03d}"


def _write_entries(entries: list[dict]):
    """写入 JSON 文件"""
    with open(KNOWLEDGE_BASE_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)