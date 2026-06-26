"""工具调用模块 — 单元测试

测试策略：
- 注册表（schema + handler 映射）不依赖外部数据
- 各工具函数通过 mock 配置文件路径来测试
"""

import json
import asyncio

import pytest


class TestToolRegistry:
    """工具注册表（registry.py）"""

    def test_get_tool_schemas_returns_all_tools(self):
        from agent.tools.registry import get_tool_schemas
        schemas = get_tool_schemas()
        assert isinstance(schemas, list)
        assert len(schemas) == 4

    def test_schemas_have_required_tools(self):
        from agent.tools.registry import get_tool_schemas
        names = {t["function"]["name"] for t in get_tool_schemas()}
        assert "get_order_status" in names
        assert "get_tracking_info" in names
        assert "get_refund_policy" in names
        assert "request_human_handoff" in names

    def test_handler_maps_match_schemas(self):
        from agent.tools.registry import TOOL_DEFINITIONS, TOOL_HANDLERS
        schema_names = {t["function"]["name"] for t in TOOL_DEFINITIONS}
        handler_names = set(TOOL_HANDLERS.keys())
        assert schema_names == handler_names, "Schema 和 Handler 不一致"

    def test_execute_unknown_tool_returns_error(self):
        from agent.tools.registry import execute_tool
        result = asyncio.run(execute_tool("nonexistent", {}))
        parsed = json.loads(result)
        assert "error" in parsed
        assert "未知工具" in parsed["error"]

    def test_execute_tool_with_wrong_args(self):
        """传参类型错误应返回友好的错误信息"""
        from agent.tools.registry import execute_tool
        result = asyncio.run(execute_tool("get_order_status", {"wrong_key": "value"}))
        parsed = json.loads(result)
        assert "error" in parsed
        # get_order_status 需要 order_id, 没有的话 key error 或 type error


class TestOrderTool:
    """get_order_status — 订单查询"""

    def test_found(self, mock_orders_file):
        from unittest.mock import patch
        from agent.tools.order_tool import get_order_status

        with patch("agent.tools.order_tool.MOCK_ORDERS_FILE", str(mock_orders_file)):
            result = get_order_status("ORD-TEST-001")
            parsed = json.loads(result)
            assert parsed["order_id"] == "ORD-TEST-001"
            assert parsed["customer_name"] == "Test User"

    def test_not_found(self, mock_orders_file):
        from unittest.mock import patch
        from agent.tools.order_tool import get_order_status

        with patch("agent.tools.order_tool.MOCK_ORDERS_FILE", str(mock_orders_file)):
            result = get_order_status("ORD-NONEXISTENT")
            parsed = json.loads(result)
            assert "error" in parsed
            assert "未找到订单" in parsed["error"]

    def test_file_missing(self):
        from unittest.mock import patch
        from agent.tools.order_tool import get_order_status

        with patch("agent.tools.order_tool.MOCK_ORDERS_FILE", "/nonexistent/path.json"):
            result = get_order_status("ORD-TEST-001")
            parsed = json.loads(result)
            assert "error" in parsed
            assert "文件不存在" in parsed["error"]


class TestHandoffTool:
    """request_human_handoff — 转人工"""

    def test_with_reason(self):
        from agent.tools.handoff_tool import request_human_handoff
        result = request_human_handoff("需要人工审核")
        parsed = json.loads(result)
        assert parsed["handoff"] is True
        assert parsed["reason"] == "需要人工审核"

    def test_without_reason(self):
        from agent.tools.handoff_tool import request_human_handoff
        result = request_human_handoff()
        parsed = json.loads(result)
        assert parsed["handoff"] is True
        assert "message" in parsed

    def test_returns_confirmation_message(self):
        from agent.tools.handoff_tool import request_human_handoff
        result = request_human_handoff("test")
        parsed = json.loads(result)
        assert "人工客服" in parsed["message"]


class TestRefundTool:
    """get_refund_policy — 退款政策查询"""

    def test_known_situation(self):
        from agent.tools.refund_tool import get_refund_policy
        result = get_refund_policy("unshipped")
        parsed = json.loads(result)
        assert "error" not in parsed
        assert parsed["policy"] == "未发货订单取消退款"

    def test_unknown_situation_returns_error(self):
        from agent.tools.refund_tool import get_refund_policy
        result = get_refund_policy("nonexistent")
        parsed = json.loads(result)
        assert "error" in parsed

    def test_all_situations_have_policies(self):
        from agent.tools.refund_tool import get_refund_policy
        situations = ["unshipped", "quality_issue", "not_as_described", "change_mind", "damaged"]
        for s in situations:
            result = get_refund_policy(s)
            parsed = json.loads(result)
            assert "error" not in parsed, f"Situation '{s}' failed"
            assert "policy" in parsed
            assert "description" in parsed
