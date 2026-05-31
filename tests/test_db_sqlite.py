"""测试数据库层 - SQLite 审计日志"""

import os
import tempfile
import pytest
from datetime import datetime

from src.db.sqlite import SQLiteAuditLogger, AuditLog


class TestSQLiteAuditLogger:
    """SQLite 审计日志测试套件"""

    @pytest.fixture
    def temp_db_path(self):
        """创建临时数据库路径"""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        yield db_path
        if os.path.exists(db_path):
            os.remove(db_path)

    @pytest.fixture
    def logger(self, temp_db_path):
        """创建审计日志记录器实例"""
        logger = SQLiteAuditLogger(db_path=temp_db_path)
        logger.init_db()
        return logger

    def test_init_db(self, logger):
        """测试数据库初始化"""
        # 验证表已创建（通过再次初始化不抛异常）
        logger.init_db()
        # 验证可以执行查询
        result = logger.query_audit_log()
        assert "records" in result
        assert "total" in result

    def test_create_audit_log(self, logger, temp_db_path):
        """测试创建审计日志"""
        log_id = logger.create_audit_log(
            batch_id="BATCH001",
            operator="test_operator",
            caliber_version="v1.0",
            his_version="his_v2.0",
            deviation_count=3,
        )
        assert log_id > 0

    def test_query_audit_log_empty(self, logger):
        """测试查询空审计日志"""
        result = logger.query_audit_log()
        assert result["records"] == []
        assert result["total"] == 0

    def test_query_audit_log_with_data(self, logger):
        """测试查询有数据的审计日志"""
        # 创建测试数据
        logger.create_audit_log(
            batch_id="BATCH001",
            operator="operator_a",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
        )
        logger.create_audit_log(
            batch_id="BATCH002",
            operator="operator_b",
            caliber_version="v1.1",
            his_version="his_v1.0",
            deviation_count=2,
        )

        # 查询所有
        result = logger.query_audit_log()
        assert result["total"] == 2
        assert len(result["records"]) == 2

    def test_query_audit_log_by_operator(self, logger):
        """测试按操作员查询审计日志"""
        logger.create_audit_log(
            batch_id="BATCH001",
            operator="operator_a",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
        )
        logger.create_audit_log(
            batch_id="BATCH002",
            operator="operator_b",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=2,
        )

        result = logger.query_audit_log(operator="operator_a")
        assert result["total"] == 1
        assert result["records"][0]["batch_id"] == "BATCH001"

    def test_query_audit_log_by_batch_id(self, logger):
        """测试按批次ID查询审计日志"""
        batch_id = "BATCH_UNIQUE_123"
        logger.create_audit_log(
            batch_id=batch_id,
            operator="operator_a",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
        )

        result = logger.query_audit_log(batch_id=batch_id)
        assert result["total"] == 1
        assert result["records"][0]["batch_id"] == batch_id

    def test_query_audit_log_by_time_range(self, logger):
        """测试按时间范围查询审计日志"""
        now = datetime.now()
        timestamp1 = now.isoformat()
        timestamp2 = now.isoformat()

        logger.create_audit_log(
            batch_id="BATCH001",
            operator="operator_a",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
            timestamp=timestamp1,
        )

        result = logger.query_audit_log(
            start_time=timestamp1,
            end_time=timestamp2,
        )
        assert result["total"] >= 1

    def test_query_audit_log_pagination(self, logger):
        """测试审计日志分页查询"""
        # 创建多条记录
        for i in range(25):
            logger.create_audit_log(
                batch_id=f"BATCH_{i:03d}",
                operator="operator_a",
                caliber_version="v1.0",
                his_version="his_v1.0",
                deviation_count=i,
            )

        # 测试第一页
        result = logger.query_audit_log(page=1, page_size=10)
        assert len(result["records"]) == 10
        assert result["total"] == 25
        assert result["page"] == 1
        assert result["total_pages"] == 3

        # 测试第二页
        result = logger.query_audit_log(page=2, page_size=10)
        assert len(result["records"]) == 10
        assert result["page"] == 2

    def test_get_audit_log_by_id(self, logger):
        """测试根据ID获取审计日志"""
        log_id = logger.create_audit_log(
            batch_id="BATCH001",
            operator="operator_a",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
        )

        result = logger.get_audit_log_by_id(log_id)
        assert result is not None
        assert result["batch_id"] == "BATCH001"
        assert result["operator"] == "operator_a"

    def test_get_audit_log_by_id_not_found(self, logger):
        """测试根据不存在的ID获取审计日志"""
        result = logger.get_audit_log_by_id(99999)
        assert result is None

    def test_delete_audit_log(self, logger):
        """测试删除审计日志"""
        log_id = logger.create_audit_log(
            batch_id="BATCH001",
            operator="operator_a",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
        )

        # 验证删除前存在
        result = logger.get_audit_log_by_id(log_id)
        assert result is not None

        # 删除
        deleted = logger.delete_audit_log(log_id)
        assert deleted is True

        # 验证删除后不存在
        result = logger.get_audit_log_by_id(log_id)
        assert result is None

    def test_delete_audit_log_not_found(self, logger):
        """测试删除不存在的审计日志"""
        deleted = logger.delete_audit_log(99999)
        assert deleted is False

    def test_audit_log_data_class(self):
        """测试 AuditLog 数据类"""
        log = AuditLog(
            id=1,
            batch_id="BATCH001",
            timestamp="2024-01-01T00:00:00",
            operator="test",
            caliber_version="v1.0",
            his_version="his_v1.0",
            deviation_count=5,
        )
        assert log.batch_id == "BATCH001"
        assert log.deviation_count == 5