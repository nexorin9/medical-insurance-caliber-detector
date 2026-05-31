"""
医保口径偏差聚合器测试
"""

import pytest
from src.comparison_engine.aggregator import (
    DeviationAggregator,
    FieldDeviationStats,
    TypeDeviationStats,
    AggregationResult,
)
from src.comparison_engine.detector import Deviation, DeviationType, RecordDeviationResult


class TestDeviationAggregator:
    """偏差聚合器测试"""

    def test_aggregator_init(self):
        """测试聚合器初始化"""
        aggregator = DeviationAggregator()
        assert aggregator._field_stats is not None
        assert aggregator._type_stats is not None
        assert aggregator._dept_stats is not None
        assert aggregator._time_stats is not None

    def test_add_record_result(self):
        """测试添加记录结果"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_b",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=5,
        )

        result = RecordDeviationResult(record_id="REC001")
        result.add_deviation(deviation1)
        result.add_deviation(deviation2)

        aggregator.add_record_result(result, timestamp="2024-01-15T10:30:00")

        assert len(aggregator._record_results) == 1
        assert aggregator._field_stats["field_a"].deviation_count == 1
        assert aggregator._field_stats["field_b"].deviation_count == 1

    def test_aggregate_by_field(self):
        """测试按字段聚合"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.TYPE_MISMATCH,
            expected_value="string",
            actual_value=123,
            severity=6,
        )
        deviation3 = Deviation(
            field_name="field_b",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=5,
        )

        result1 = RecordDeviationResult(record_id="REC001")
        result1.add_deviation(deviation1)
        result1.add_deviation(deviation2)

        result2 = RecordDeviationResult(record_id="REC002")
        result2.add_deviation(deviation3)

        aggregator.add_record_result(result1)
        aggregator.add_record_result(result2)

        by_field = aggregator.aggregate_by_field()

        assert "field_a" in by_field
        assert "field_b" in by_field
        assert by_field["field_a"]["deviation_count"] == 2
        assert by_field["field_b"]["deviation_count"] == 1
        assert by_field["field_a"]["max_severity"] == 8

    def test_aggregate_by_type(self):
        """测试按类型聚合"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_b",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=200,
            severity=9,
        )
        deviation3 = Deviation(
            field_name="field_c",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=5,
        )

        result1 = RecordDeviationResult(record_id="REC001")
        result1.add_deviation(deviation1)

        result2 = RecordDeviationResult(record_id="REC002")
        result2.add_deviation(deviation2)

        result3 = RecordDeviationResult(record_id="REC003")
        result3.add_deviation(deviation3)

        aggregator.add_record_result(result1)
        aggregator.add_record_result(result2)
        aggregator.add_record_result(result3)

        by_type = aggregator.aggregate_by_type()

        assert "domain_violation" in by_type
        assert "missing_value" in by_type
        assert by_type["domain_violation"]["count"] == 2
        assert by_type["missing_value"]["count"] == 1

    def test_aggregate_by_dept(self):
        """测试按科室聚合"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_b",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=5,
        )

        # record_id 格式假设为 DEPT_RECORD_ID
        result1 = RecordDeviationResult(record_id="DEPT001_REC001")
        result1.add_deviation(deviation1)

        result2 = RecordDeviationResult(record_id="DEPT002_REC002")
        result2.add_deviation(deviation2)

        aggregator.add_record_result(result1)
        aggregator.add_record_result(result2)

        by_dept = aggregator.aggregate_by_dept()

        assert "DEPT001" in by_dept
        assert "DEPT002" in by_dept
        assert by_dept["DEPT001"]["deviation_count"] == 1
        assert by_dept["DEPT002"]["deviation_count"] == 1

    def test_aggregate_by_time(self):
        """测试按时间聚合"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_b",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=5,
        )

        result1 = RecordDeviationResult(record_id="REC001")
        result1.add_deviation(deviation1)

        result2 = RecordDeviationResult(record_id="REC002")
        result2.add_deviation(deviation2)

        aggregator.add_record_result(result1, timestamp="2024-01-15T10:30:00")
        aggregator.add_record_result(result2, timestamp="2024-02-20T14:00:00")

        by_time = aggregator.aggregate_by_time()

        assert "2024-01" in by_time
        assert "2024-02" in by_time
        assert by_time["2024-01"]["deviation_count"] == 1
        assert by_time["2024-02"]["deviation_count"] == 1

    def test_aggregate_by_time_quarterly(self):
        """测试按季度时间聚合"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )

        result1 = RecordDeviationResult(record_id="REC001")
        result1.add_deviation(deviation1)

        aggregator.add_record_result(result1, timestamp="2024-02-15T10:30:00")

        by_quarter = aggregator.aggregate_by_time(granularity="quarter")

        assert "2024-Q1" in by_quarter
        assert by_quarter["2024-Q1"]["deviation_count"] == 1

    def test_get_full_aggregation(self):
        """测试完整聚合结果"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )

        result1 = RecordDeviationResult(record_id="REC001")
        result1.add_deviation(deviation1)

        result2 = RecordDeviationResult(record_id="REC002")
        result2.is_compliant = True  # 无偏差

        aggregator.add_record_result(result1)
        aggregator.add_record_result(result2)

        full = aggregator.get_full_aggregation()

        assert full.total_records == 2
        assert full.total_deviations == 1
        assert full.compliant_count == 1
        assert full.non_compliant_count == 1
        assert full.compliance_rate == 0.5

    def test_severity_calculation(self):
        """测试严重程度计算"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.TYPE_MISMATCH,
            expected_value="string",
            actual_value=123,
            severity=4,
        )

        result = RecordDeviationResult(record_id="REC001")
        result.add_deviation(deviation1)
        result.add_deviation(deviation2)

        aggregator.add_record_result(result)

        by_field = aggregator.aggregate_by_field()

        assert by_field["field_a"]["avg_severity"] == 6.0
        assert by_field["field_a"]["max_severity"] == 8

    def test_deviation_type_breakdown_in_time(self):
        """测试时间段聚合中的类型分布"""
        aggregator = DeviationAggregator()

        deviation1 = Deviation(
            field_name="field_a",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="field_b",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=5,
        )

        result1 = RecordDeviationResult(record_id="REC001")
        result1.add_deviation(deviation1)

        result2 = RecordDeviationResult(record_id="REC002")
        result2.add_deviation(deviation2)

        aggregator.add_record_result(result1, timestamp="2024-01-15T10:30:00")
        aggregator.add_record_result(result2, timestamp="2024-01-20T14:00:00")

        by_time = aggregator.aggregate_by_time()

        assert by_time["2024-01"]["type_breakdown"]["domain_violation"] == 1
        assert by_time["2024-01"]["type_breakdown"]["missing_value"] == 1


class TestFieldDeviationStats:
    """字段偏差统计测试"""

    def test_add_deviation(self):
        """测试添加偏差"""
        stats = FieldDeviationStats(field_name="test_field")
        deviation = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )

        stats.add_deviation(deviation, "REC001")

        assert stats.deviation_count == 1
        assert stats.max_severity == 8
        assert "REC001" in stats.records

    def test_calculate_avg_severity(self):
        """测试平均严重程度计算"""
        stats = FieldDeviationStats(field_name="test_field")
        deviation1 = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        deviation2 = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=4,
        )

        stats.add_deviation(deviation1, "REC001")
        stats.add_deviation(deviation2, "REC002")
        stats.calculate_avg_severity()

        assert stats.avg_severity == 6.0

    def test_to_dict(self):
        """测试字典转换"""
        stats = FieldDeviationStats(field_name="test_field")
        deviation = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="[0, 100]",
            actual_value=150,
            severity=8,
        )
        stats.add_deviation(deviation, "REC001")

        result = stats.to_dict()

        assert result["field_name"] == "test_field"
        assert result["deviation_count"] == 1
        assert result["affected_records"] == 1
        assert result["max_severity"] == 8