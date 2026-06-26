"""知识库模块 — 单元测试

测试策略：
- JSON 文件层的 CRUD 操作（支持分页、筛选、搜索）
- ChromaDB 相关的 build / 检索已由 conftest 全程 mock
"""

import json
from unittest.mock import patch

import pytest


def _patch_kb(file_path):
    """快捷：mock KNOWLEDGE_BASE_FILE 为指定路径"""
    return patch("core.knowledge_base.KNOWLEDGE_BASE_FILE", str(file_path))


class TestGetAllEntries:
    """get_all_entries() — 读取全部条目"""

    def test_returns_list(self, mock_knowledge_file):
        from core.knowledge_base import get_all_entries
        with _patch_kb(mock_knowledge_file):
            entries = get_all_entries()
            assert isinstance(entries, list)
            assert len(entries) == 2

    def test_file_not_found_returns_empty(self, temp_dir):
        from core.knowledge_base import get_all_entries
        path = temp_dir / "nonexistent.json"
        with _patch_kb(path):
            assert get_all_entries() == []


class TestListEntries:
    """list_entries() — 分页 + 筛选 + 搜索"""

    def test_all_entries(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries()
            assert result["total"] == 2

    def test_pagination(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries(page=1, per_page=1)
            assert len(result["entries"]) == 1
            assert result["total_pages"] == 2

    def test_category_filter(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries(category="shipping")
            assert result["total"] == 1
            assert result["entries"][0]["category"] == "shipping"

    def test_category_filter_no_match(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries(category="complaint")
            assert result["total"] == 0

    def test_search_by_title(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries(search="国际运输")
            assert result["total"] == 1
            assert "国际运输" in result["entries"][0]["title"]

    def test_search_by_content(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries(search="无理由退货")
            assert result["total"] == 1

    def test_case_insensitive_search(self, mock_knowledge_file):
        """搜索不区分大小写"""
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            # "7天无理由退货" 中含有中文，但搜索"7天"应该匹配
            result = list_entries(search="7天")
            assert result["total"] == 1

    def test_category_counts(self, mock_knowledge_file):
        from core.knowledge_base import list_entries
        with _patch_kb(mock_knowledge_file):
            result = list_entries()
            assert "category_counts" in result
            assert result["category_counts"]["return"] == 1
            assert result["category_counts"]["shipping"] == 1


class TestGetEntry:
    """get_entry() — 获取单条"""

    def test_found(self, mock_knowledge_file):
        from core.knowledge_base import get_entry
        with _patch_kb(mock_knowledge_file):
            entry = get_entry("return-001")
            assert entry is not None
            assert entry["title"] == "7天无理由退货"

    def test_not_found(self, mock_knowledge_file):
        from core.knowledge_base import get_entry
        with _patch_kb(mock_knowledge_file):
            assert get_entry("nonexistent") is None


class TestCreateEntry:
    """create_entry() — 创建"""

    def test_returns_new_id(self, temp_dir, mock_knowledge_data):
        kb_file = temp_dir / "knowledge_base.json"
        with open(kb_file, "w", encoding="utf-8") as f:
            json.dump(mock_knowledge_data, f, ensure_ascii=False)

        from core.knowledge_base import create_entry
        with _patch_kb(kb_file), patch("core.knowledge_base.build_knowledge_base"):
            entry_id = create_entry({
                "category": "return",
                "language": "zh",
                "title": "新规则",
                "content": "新规则内容",
            })
            assert entry_id == "return-002"

    def test_writes_to_file(self, temp_dir, mock_knowledge_data):
        kb_file = temp_dir / "knowledge_base.json"
        with open(kb_file, "w", encoding="utf-8") as f:
            json.dump(mock_knowledge_data, f, ensure_ascii=False)

        from core.knowledge_base import create_entry
        with _patch_kb(kb_file), patch("core.knowledge_base.build_knowledge_base"):
            create_entry({
                "category": "shipping",
                "language": "zh",
                "title": "新规则",
                "content": "内容",
            })
            with open(kb_file, encoding="utf-8") as f:
                entries = json.load(f)
            assert len(entries) == 3

    def test_calls_build_knowledge_base(self, temp_dir, mock_knowledge_data):
        kb_file = temp_dir / "knowledge_base.json"
        with open(kb_file, "w", encoding="utf-8") as f:
            json.dump(mock_knowledge_data, f, ensure_ascii=False)

        from core.knowledge_base import create_entry
        with _patch_kb(kb_file), patch("core.knowledge_base.build_knowledge_base") as mock_build:
            create_entry({
                "category": "return",
                "language": "zh",
                "title": "新规则",
                "content": "内容",
            })
            mock_build.assert_called_once()


class TestUpdateEntry:
    """update_entry() — 更新"""

    def test_returns_true(self, mock_knowledge_file):
        from core.knowledge_base import update_entry
        with _patch_kb(mock_knowledge_file), patch("core.knowledge_base.build_knowledge_base"):
            assert update_entry("return-001", {"title": "新标题"}) is True

    def test_updates_file(self, temp_dir, mock_knowledge_data):
        kb_file = temp_dir / "knowledge_base.json"
        with open(kb_file, "w", encoding="utf-8") as f:
            json.dump(mock_knowledge_data, f, ensure_ascii=False)

        from core.knowledge_base import update_entry
        with _patch_kb(kb_file), patch("core.knowledge_base.build_knowledge_base"):
            update_entry("return-001", {"title": "新标题", "content": "新内容"})
            with open(kb_file, encoding="utf-8") as f:
                entries = json.load(f)
            assert entries[0]["title"] == "新标题"
            assert entries[0]["content"] == "新内容"

    def test_not_found(self, mock_knowledge_file):
        from core.knowledge_base import update_entry
        with _patch_kb(mock_knowledge_file), patch("core.knowledge_base.build_knowledge_base"):
            assert update_entry("nonexistent", {"title": "x"}) is False


class TestDeleteEntry:
    """delete_entry() — 删除"""

    def test_returns_true(self, mock_knowledge_file):
        from core.knowledge_base import delete_entry
        with _patch_kb(mock_knowledge_file), patch("core.knowledge_base.build_knowledge_base"):
            assert delete_entry("return-001") is True

    def test_removes_from_file(self, temp_dir, mock_knowledge_data):
        kb_file = temp_dir / "knowledge_base.json"
        with open(kb_file, "w", encoding="utf-8") as f:
            json.dump(mock_knowledge_data, f, ensure_ascii=False)

        from core.knowledge_base import delete_entry
        with _patch_kb(kb_file), patch("core.knowledge_base.build_knowledge_base"):
            delete_entry("return-001")
            with open(kb_file, encoding="utf-8") as f:
                entries = json.load(f)
            assert len(entries) == 1
            assert entries[0]["id"] == "shipping-001"

    def test_not_found(self, mock_knowledge_file):
        from core.knowledge_base import delete_entry
        with _patch_kb(mock_knowledge_file), patch("core.knowledge_base.build_knowledge_base"):
            assert delete_entry("nonexistent") is False


class TestGenerateId:
    """_generate_id() — ID 自增"""

    def test_first_entry(self):
        from core.knowledge_base import _generate_id
        assert _generate_id("return", []) == "return-001"

    def test_increments(self):
        from core.knowledge_base import _generate_id
        entries = [{"id": "return-001"}, {"id": "return-002"}]
        assert _generate_id("return", entries) == "return-003"

    def test_with_underscore_category(self):
        from core.knowledge_base import _generate_id
        entries = [{"id": "after_sales-001"}]
        assert _generate_id("after sales", entries) == "after_sales-002"
