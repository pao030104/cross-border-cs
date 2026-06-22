"""知识库管理 — 从 JSON 构建 ChromaDB 向量库"""

import json
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from config import CHROMA_DIR, KNOWLEDGE_BASE_FILE

# 集合名称
COLLECTION_NAME = "after_sales_kb"


def _get_client() -> chromadb.PersistentClient:
    return chromadb.PersistentClient(path=CHROMA_DIR)


def _get_collection(client: chromadb.PersistentClient):
    """获取或创建集合"""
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
        entries = json.load(f)

    client = _get_client()

    # 删除旧集合重新创建
    for name in [COLLECTION_NAME]:
        try:
            client.delete_collection(name)
        except (ValueError, chromadb.errors.NotFoundError):
            pass

    collection = client.create_collection(COLLECTION_NAME, embedding_function=DefaultEmbeddingFunction())

    ids = []
    documents = []
    metadatas = []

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

    print(f"[知识库] 构建完成: {len(entries)} 条规则, 维度 384")


def get_knowledge_count() -> int:
    """返回知识库中的规则数量"""
    client = _get_client()
    try:
        col = client.get_collection(COLLECTION_NAME)
        return col.count()
    except ValueError:
        return 0
