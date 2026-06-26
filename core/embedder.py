"""文本向量化 — 使用 ChromaDB 默认嵌入模型（all-MiniLM-L6-v2）"""

from __future__ import annotations

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

_ef = DefaultEmbeddingFunction()


def embed(texts: list[str]) -> list[list[float]]:
    """将文本列表转为向量

    Args:
        texts: 文本列表

    Returns:
        向量列表，每个向量维度为 384
    """
    return _ef(texts)


def embed_query(text: str) -> list[float]:
    """将单条查询文本转为向量"""
    return _ef([text])[0]