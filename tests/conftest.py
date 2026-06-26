"""pytest 共享 fixtures — mock 外部依赖，确保测试隔离"""
import json
import sys
import unittest.mock as mock
from pathlib import Path

import pytest

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ─── 通用 Fixtures ────────────────────────────────────────


@pytest.fixture
def temp_dir(tmp_path) -> Path:
    """临时目录，测试用数据文件都放这里，用完自动清理"""
    return tmp_path


@pytest.fixture
def mock_knowledge_data() -> list[dict]:
    """知识库测试样本数据"""
    return [
        {
            "id": "return-001",
            "category": "return",
            "language": "zh",
            "title": "7天无理由退货",
            "content": "买家自签收次日起7天内，可申请无理由退货。非质量问题的退货，运费由买家承担。",
        },
        {
            "id": "shipping-001",
            "category": "shipping",
            "language": "zh",
            "title": "国际运输时间",
            "content": "国际快递标准运输时间为10-15个工作日。",
        },
    ]


@pytest.fixture
def mock_knowledge_file(temp_dir, mock_knowledge_data) -> Path:
    """创建一个临时的 knowledge_base.json"""
    path = temp_dir / "knowledge_base.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mock_knowledge_data, f, ensure_ascii=False, indent=2)
    return path


@pytest.fixture
def mock_orders_data() -> list[dict]:
    """订单 Mock 数据"""
    return [
        {
            "order_id": "ORD-TEST-001",
            "customer_name": "Test User",
            "product": "Test Product",
            "status": "shipped",
            "price": 29.99,
        },
    ]


@pytest.fixture
def mock_orders_file(temp_dir, mock_orders_data) -> Path:
    """创建一个临时的 mock_orders.json"""
    path = temp_dir / "mock_orders.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mock_orders_data, f, ensure_ascii=False, indent=2)
    return path


# ─── 自动 mock ChromaDB ──────────────────────────────────
# ChromaDB 依赖 onnxruntime（约 200MB），每次测试加载太重。
# 这里全程 mock，所有测试都不碰真实 ChromaDB。


@pytest.fixture(autouse=True)
def _mock_chromadb():
    """所有测试自动 mock ChromaDB（避免 onnxruntime 模型加载）"""
    mock_collection = mock.MagicMock()
    mock_collection.count.return_value = 0
    mock_collection.query.return_value = {
        "ids": [[]],
        "documents": [[]],
        "metadatas": [[]],
        "distances": [[]],
    }

    mock_client = mock.MagicMock()
    mock_client.get_collection.side_effect = ValueError("not found (mocked)")
    mock_client.create_collection.return_value = mock_collection

    with mock.patch("chromadb.PersistentClient", return_value=mock_client):
        yield


# ─── FastAPI TestClient（API 测试用） ─────────────────────


@pytest.fixture
def client(temp_dir):
    """FastAPI TestClient — 同时 mock 了 LLM、MySQL、存储路径

    用法:
        def test_xxx(client):
            resp = client.get("/health")
            assert resp.status_code == 200
    """
    from fastapi.testclient import TestClient

    # Mock MySQL 连接池（seed_admin 会静默跳过）
    mysql_patcher = mock.patch("core.database.get_pool")
    mysql_patcher.start()

    # Mock LLM API 调用
    llm_patcher = mock.patch("agent.router._llm_call")
    mock_llm = llm_patcher.start()

    async def mock_llm_fn(payload, stream=False):
        content = "您好，很高兴为您服务！请问有什么可以帮助您的？"
        if stream:
            return {"data": _make_stream_response(content)}
        return {
            "data": {
                "choices": [
                    {
                        "message": {
                            "content": content,
                            "role": "assistant",
                        }
                    }
                ]
            }
        }

    mock_llm.side_effect = mock_llm_fn

    # Mock 存储路径指向临时目录
    storage_patcher = mock.patch("core.storage.CONVERSATIONS_DIR", str(temp_dir))
    storage_patcher.start()

    # Mock RAG 检索（永远返回空）
    retriever_patcher = mock.patch("core.retriever.search", return_value=[])
    retriever_patcher.start()

    from main import app

    with TestClient(app) as c:
        yield c

    for p in (mysql_patcher, llm_patcher, storage_patcher, retriever_patcher):
        p.stop()


class _MockStreamContext:
    """模拟 httpx.AsyncClient.stream() 返回的 AsyncContextManager

    router.py 中这样使用:
        resp_cm = stream_result["data"]
        async with resp_cm as resp:
            async for line in resp.aiter_lines():
    """

    def __init__(self, text: str):
        self._text = text

    async def __aenter__(self):
        """async with 进入时返回一个带有 aiter_lines 方法的对象"""
        mock_resp = mock.AsyncMock()

        async def aiter_lines():
            for char in self._text:
                chunk = json.dumps(
                    {"choices": [{"delta": {"content": char}}]}
                )
                yield f"data: {chunk}"
            yield "data: [DONE]"

        mock_resp.aiter_lines = aiter_lines
        return mock_resp

    async def __aexit__(self, *args):
        pass


def _make_stream_response(text: str) -> _MockStreamContext:
    """构造 mock SSE 流式响应"""
    return _MockStreamContext(text)
