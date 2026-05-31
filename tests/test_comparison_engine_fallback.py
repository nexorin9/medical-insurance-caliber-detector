"""
医保口径偏差检测器 - 边界处理与降级策略测试
"""

import pytest
from src.comparison_engine.fallback import (
    FallbackHandler,
    FallbackResult,
    DegradationEvent,
    DegradationReason,
)
from src.comparison_engine.detector import Deviation, DeviationType, SeverityLevel


class TestFallbackHandler:
    """边界处理与降级策略测试"""

    def test_handler_init(self):
        """测试处理器初始化"""
        handler = FallbackHandler()
        assert handler._degradation_log is not None
        assert len(handler._degradation_log) == 0

    def test_handle_unparseable_caliber(self):
        """测试口径文档无法解析处理"""
        handler = FallbackHandler()

        result = handler.handle_unparseable_caliber(
            field_name="settlement_amount",
            raw_caliber_content={"type": "invalid"},
            parser_error="Invalid JSON format"
        )

        assert result.degraded is True
        assert result.deviation is not None
        assert result.deviation.field_name == "settlement_amount"
        assert result.deviation.deviation_type == DeviationType.DOMAIN_VIOLATION
        assert result.degradation_event is not None
        assert result.degradation_event.reason == DegradationReason.UNPARSEABLE_CALIBER
        assert len(handler._degradation_log) == 1

    def test_handle_unmapped_field(self):
        """测试HIS字段无映射处理"""
        handler = FallbackHandler()

        result = handler.handle_unmapped_field(
            his_field_name="his_private_field_001",
            mapped_caliber_fields=["field_a", "field_b"]
        )

        assert result.degraded is True
        assert result.deviation is not None
        assert result.deviation.field_name == "his_private_field_001"
        assert result.deviation.deviation_type == DeviationType.MAPPING_MISSING
        assert result.degradation_event is not None
        assert result.degradation_event.reason == DegradationReason.UNMAPPED_FIELD
        assert len(handler._degradation_log) == 1

    def test_handle_ambiguous_deviation(self):
        """测试差异值边界模糊处理"""
        handler = FallbackHandler()

        result = handler.handle_ambiguous_deviation(
            field_name="reimbursement_rate",
            actual_value=0.885,
            expected_value=0.88,
            boundary_confidence=0.65
        )

        assert result.degraded is True
        assert result.deviation is not None
        assert result.deviation.field_name == "reimbursement_rate"
        assert "[疑似]" in result.deviation.suggestion
        assert result.degradation_event is not None
        assert result.degradation_event.reason == DegradationReason.AMBIGUOUS_DEVIATION
        assert len(handler._degradation_log) == 1

    def test_handle_ambiguous_deviation_high_confidence(self):
        """测试高置信度边界模糊处理"""
        handler = FallbackHandler()

        result = handler.handle_ambiguous_deviation(
            field_name="reimbursement_rate",
            actual_value=0.885,
            expected_value=0.88,
            boundary_confidence=0.85
        )

        assert result.degraded is True
        assert result.deviation is not None
        assert result.degradation_event is not None
        assert len(handler._degradation_log) == 1

    def test_handle_missing_caliber_version(self):
        """测试缺少口径版本处理"""
        handler = FallbackHandler()

        result = handler.handle_missing_caliber_version(
            field_name="medical_type",
            available_versions=["2024.1", "2024.2"],
            used_version="2024.2"
        )

        assert result.degraded is True
        assert result.deviation is not None
        assert result.deviation.field_name == "medical_type"
        assert result.deviation.deviation_type == DeviationType.CALIBER_VERSION_DIFF
        assert result.degradation_event is not None
        assert result.degradation_event.reason == DegradationReason.MISSING_CALIBER_VERSION
        assert len(handler._degradation_log) == 1

    def test_get_degradation_log(self):
        """测试获取降级事件日志"""
        handler = FallbackHandler()

        handler.handle_unmapped_field(
            his_field_name="field_x",
            mapped_caliber_fields=[]
        )
        handler.handle_unparseable_caliber(
            field_name="field_y",
            raw_caliber_content={},
            parser_error="parse error"
        )

        log = handler.get_degradation_log()

        assert len(log) == 2
        assert log[0]["reason"] == "unmapped_field"
        assert log[1]["reason"] == "unparseable_caliber"

    def test_get_degradation_summary(self):
        """测试获取降级事件汇总"""
        handler = FallbackHandler()

        handler.handle_unmapped_field(
            his_field_name="field_a",
            mapped_caliber_fields=[]
        )
        handler.handle_unmapped_field(
            his_field_name="field_b",
            mapped_caliber_fields=[]
        )
        handler.handle_unparseable_caliber(
            field_name="field_c",
            raw_caliber_content={},
            parser_error="error"
        )

        summary = handler.get_degradation_summary()

        assert summary["unmapped_field"] == 2
        assert summary["unparseable_caliber"] == 1

    def test_clear_log(self):
        """测试清空调式日志"""
        handler = FallbackHandler()

        handler.handle_unmapped_field(
            his_field_name="field_x",
            mapped_caliber_fields=[]
        )
        assert len(handler._degradation_log) == 1

        handler.clear_log()
        assert len(handler._degradation_log) == 0

    def test_multiple_degradation_events(self):
        """测试多次降级事件"""
        handler = FallbackHandler()

        # 触发多个降级
        handler.handle_unmapped_field("field_a", [])
        handler.handle_unmapped_field("field_b", [])
        handler.handle_unparseable_caliber("field_c", {}, "error1")
        handler.handle_ambiguous_deviation("field_d", 100, 90, 0.5)
        handler.handle_missing_caliber_version("field_e", ["v1"], "v1")

        assert len(handler._degradation_log) == 5
        summary = handler.get_degradation_summary()
        assert summary["unmapped_field"] == 2
        assert summary["unparseable_caliber"] == 1
        assert summary["ambiguous_deviation"] == 1
        assert summary["missing_caliber_version"] == 1


class TestDegradationEvent:
    """降级事件测试"""

    def test_event_to_dict(self):
        """测试事件转字典"""
        event = DegradationEvent(
            timestamp="2024-01-15T10:30:00",
            reason=DegradationReason.UNMAPPED_FIELD,
            field_name="test_field",
            details="Test details",
            suggested_action="Check mapping",
            original_value="original"
        )

        d = event.to_dict()

        assert d["timestamp"] == "2024-01-15T10:30:00"
        assert d["reason"] == "unmapped_field"
        assert d["field_name"] == "test_field"
        assert d["details"] == "Test details"
        assert d["suggested_action"] == "Check mapping"
        assert d["original_value"] == "original"


class TestFallbackResult:
    """降级结果测试"""

    def test_result_with_deviation(self):
        """测试带偏差的降级结果"""
        deviation = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=SeverityLevel.WARNING
        )
        result = FallbackResult(
            deviation=deviation,
            degraded=True
        )

        assert result.degraded is True
        assert result.deviation is not None
        assert result.degradation_event is None

    def test_result_to_dict(self):
        """测试降级结果转字典"""
        deviation = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=SeverityLevel.WARNING
        )
        result = FallbackResult(
            deviation=deviation,
            degraded=True
        )

        d = result.to_dict()

        assert d["degraded"] is True
        assert d["deviation"]["field_name"] == "test_field"
        assert d["degradation_event"] is None