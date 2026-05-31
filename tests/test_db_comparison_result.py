"""测试比对结果存储模块"""

import json
import os
import tempfile
from datetime import datetime

import pytest

from src.db.comparison_result import ComparisonResultStore, ComparisonResult


@pytest.fixture
def temp_db():
    """创建临时数据库"""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def store(temp_db):
    """创建比对结果存储器实例"""
    return ComparisonResultStore(db_path=temp_db)


class TestComparisonResultStore:
    """测试 ComparisonResultStore 类"""

    def test_init_db(self, store):
        """测试数据库初始化"""
        assert os.path.exists(store.db_path)

    def test_store_comparison_result(self, store):
        """测试存储比对结果"""
        result = store.store_comparison_result(
            batch_id="BATCH_001",
            operator="test_operator",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=3,
            deviation_detail=[
                {"field": "amount", "type": "domain_violation", "value": 1500},
                {"field": "date", "type": "missing_value", "value": None},
            ],
        )
        assert result > 0

    def test_query_comparison_history_no_filter(self, store):
        """测试查询全部历史"""
        # 存储几条记录
        store.store_comparison_result(
            batch_id="BATCH_001",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=1,
            deviation_detail=[],
        )
        store.store_comparison_result(
            batch_id="BATCH_002",
            operator="op2",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=2,
            deviation_detail=[],
        )

        results = store.query_comparison_history()
        assert len(results) == 2

    def test_query_comparison_history_by_operator(self, store):
        """测试按操作员查询"""
        store.store_comparison_result(
            batch_id="BATCH_001",
            operator="alice",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=1,
            deviation_detail=[],
        )
        store.store_comparison_result(
            batch_id="BATCH_002",
            operator="bob",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=2,
            deviation_detail=[],
        )

        results = store.query_comparison_history(operator="alice")
        assert len(results) == 1
        assert results[0]["operator"] == "alice"

    def test_query_comparison_history_by_batch_id(self, store):
        """测试按批次ID查询"""
        store.store_comparison_result(
            batch_id="BATCH_unique_123",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=5,
            deviation_detail=[],
        )

        results = store.query_comparison_history(batch_id="BATCH_unique_123")
        assert len(results) == 1
        assert results[0]["batch_id"] == "BATCH_unique_123"

    def test_export_comparison_result_as_jsonl(self, store, temp_db):
        """测试导出为 JSONL 格式"""
        store.store_comparison_result(
            batch_id="BATCH_001",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=3,
            deviation_detail=[{"field": "test"}],
        )

        output_path = temp_db.replace(".db", "_export.jsonl")
        count = store.export_comparison_result_as_jsonl(output_path)

        assert count == 1
        assert os.path.exists(output_path)

        with open(output_path, "r", encoding="utf-8") as f:
            line = f.readline()
            record = json.loads(line)
            assert record["batch_id"] == "BATCH_001"
            assert record["deviation_count"] == 3

        os.unlink(output_path)

    def test_export_by_batch_id(self, store, temp_db):
        """测试按批次ID导出"""
        store.store_comparison_result(
            batch_id="BATCH_target",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=10,
            deviation_detail=[],
        )
        store.store_comparison_result(
            batch_id="BATCH_other",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=1,
            deviation_detail=[],
        )

        output_path = temp_db.replace(".db", "_filtered.jsonl")
        count = store.export_comparison_result_as_jsonl(output_path, batch_id="BATCH_target")

        assert count == 1

        with open(output_path, "r", encoding="utf-8") as f:
            record = json.loads(f.readline())
            assert record["batch_id"] == "BATCH_target"

        os.unlink(output_path)

    def test_get_result_by_batch_id(self, store):
        """测试根据批次ID获取结果"""
        store.store_comparison_result(
            batch_id="BATCH_fetch_test",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=7,
            deviation_detail=[{"field": "fetch_test"}],
        )

        result = store.get_result_by_batch_id("BATCH_fetch_test")
        assert result is not None
        assert result["batch_id"] == "BATCH_fetch_test"
        assert result["deviation_count"] == 7
        assert len(result["deviation_detail"]) == 1

    def test_get_result_by_batch_id_not_found(self, store):
        """测试获取不存在的批次"""
        result = store.get_result_by_batch_id("NON_EXISTENT_BATCH")
        assert result is None

    def test_query_with_time_range(self, store):
        """测试时间范围查询"""
        before = datetime.now().isoformat()
        store.store_comparison_result(
            batch_id="BATCH_time_test",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=1,
            deviation_detail=[],
        )
        after = datetime.now().isoformat()

        results = store.query_comparison_history(start_time=before, end_time=after)
        assert len(results) >= 1

        batch_ids = [r["batch_id"] for r in results]
        assert "BATCH_time_test" in batch_ids

    def test_query_limit(self, store):
        """测试查询 limit 参数"""
        # 存储多条记录
        for i in range(10):
            store.store_comparison_result(
                batch_id=f"BATCH_LIMIT_{i}",
                operator="op1",
                his_version="v1.0",
                caliber_version="v2.0",
                deviation_count=i,
                deviation_detail=[],
            )

        results = store.query_comparison_history(limit=5)
        assert len(results) == 5

    def test_deviation_detail_serialization(self, store):
        """测试偏差明细的序列化/反序列化"""
        original_detail = [
            {"field": "field1", "type": "domain_violation", "expected": 100, "actual": 200},
            {"field": "field2", "type": "formula_mismatch", "expected": "A", "actual": "B"},
            {"nested": {"key": "value"}},
        ]

        store.store_comparison_result(
            batch_id="BATCH_serialization_test",
            operator="op1",
            his_version="v1.0",
            caliber_version="v2.0",
            deviation_count=3,
            deviation_detail=original_detail,
        )

        result = store.get_result_by_batch_id("BATCH_serialization_test")

        assert len(result["deviation_detail"]) == 3
        assert result["deviation_detail"][0]["field"] == "field1"
        assert result["deviation_detail"][1]["type"] == "formula_mismatch"
        assert result["deviation_detail"][2]["nested"]["key"] == "value"