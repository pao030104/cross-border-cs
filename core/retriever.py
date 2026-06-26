"""向量检索 — 从 ChromaDB 查询与用户问题最相关的知识"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from config import CHROMA_DIR
from core.knowledge_base import COLLECTION_NAME

TOP_K = 3             # 每次检索返回 Top-K 条
_client: chromadb.PersistentClient | None = None
_collection: chromadb.Collection | None = None


def _get_client() -> chromadb.PersistentClient:
    """获取 ChromaDB 客户端（单例，避免每次请求都新建）"""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_DIR)
    return _client


def _get_collection() -> chromadb.Collection | None:
    """获取 ChromaDB 集合（单例）"""
    global _collection
    if _collection is None:
        client = _get_client()
        try:
            _collection = client.get_collection(
                COLLECTION_NAME,
                embedding_function=DefaultEmbeddingFunction(),
            )
        except ValueError:
            return None
    return _collection


def reload_collection():
    """当知识库重建后，重新加载集合（清除缓存）"""
    global _collection
    _collection = None
    return _get_collection()


def search(query: str, k: int = TOP_K) -> list[dict]:
    """检索与查询最相关的知识

    Args:
        query: 用户问题
        k: 返回条数（最大 20）

    Returns:
        [{"id": str, "title": str, "content": str, "category": str, "score": float}, ...]
    """
    collection = _get_collection()
    if collection is None:
        return []

    k = min(k, 20)  # 限制最大值，防止滥用

    results = collection.query(
        query_texts=[query],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    if not results["ids"] or not results["ids"][0]:
        return []

    hits: list[dict[str, Any]] = []
    for i in range(len(results["ids"][0])):
        doc = results["documents"][0][i]
        meta = results["metadatas"][0][i]
        distance = results["distances"][0][i]
        # ChromaDB 返回的是 L2 距离，越小越相似。转为 0-1 分数
        score = max(0.0, 1.0 - distance / 2.0)

        # 从 doc 还原 title + content
        title = meta.get("title", "")
        content = doc
        if title and isinstance(content, str) and content.startswith(f"{title}："):
            content = content[len(title) + 1 :]

        hits.append({
            "id": results["ids"][0][i],
            "title": title,
            "content": content,
            "category": meta.get("category", ""),
            "score": round(score, 3),
        })

    return hits


def clear_cache():
    """清空客户端缓存（测试/重建时使用）"""
    global _client, _collection
    _client = None
    _collection = None