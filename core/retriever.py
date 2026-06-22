"""向量检索 — 从 ChromaDB 查询与用户问题最相关的知识"""

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from config import CHROMA_DIR
from core.knowledge_base import COLLECTION_NAME

TOP_K = 3             # 每次检索返回 Top-K 条


def search(query: str, k: int = TOP_K) -> list[dict]:
    """检索与查询最相关的知识

    Args:
        query: 用户问题
        k: 返回条数

    Returns:
        [{"id": str, "title": str, "content": str, "category": str, "score": float}, ...]
    """
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    try:
        collection = client.get_collection(
            COLLECTION_NAME,
            embedding_function=DefaultEmbeddingFunction(),
        )
    except ValueError:
        return []

    results = collection.query(
        query_texts=[query],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    if not results["ids"] or not results["ids"][0]:
        return []

    hits = []
    for i in range(len(results["ids"][0])):
        doc = results["documents"][0][i]
        meta = results["metadatas"][0][i]
        distance = results["distances"][0][i]
        # ChromaDB 返回的是 L2 距离，越小越相似。转为 0-1 分数
        score = max(0.0, 1.0 - distance / 2.0)

        # 从 doc 还原 title + content
        title = meta.get("title", "")
        content = doc
        if title and content.startswith(f"{title}："):
            content = content[len(title) + 1:]

        hits.append({
            "id": results["ids"][0][i],
            "title": title,
            "content": content,
            "category": meta.get("category", ""),
            "score": round(score, 3),
        })

    return hits
