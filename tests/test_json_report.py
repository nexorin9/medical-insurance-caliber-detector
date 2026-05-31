"""
测试 JSON 报告生成器
"""

import pytest
from src.report_generator.json_report import (
    JsonReportGenerator,
    DeviationListItem,
    JsonReportSummary
)
from src.comparison_engine.detector import (
    Deviation,
    DeviationType,
    RecordDeviationResult,
    SeverityLevel
)


class TestJsonReportGenerator:
    """JSON 报告生成器测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.generator = JsonReportGenerator()

    def test_generate_json_report_basic(self):
        """测试基本 JSON 报告生成"""
        record_results = [
            RecordDeviationResult(record_id="R001"),
            RecordDeviationResult(record_id="R002"),
        ]

        # 添加偏差到 R001
        deviation1 = Deviation(
            field_name="total_fee",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=">=0",
            actual_value=-100,
            severity=SeverityLevel.ERROR,
            suggestion="费用不能为负数"
        )
        record_results[0].add_deviation(deviation1)

        batch_id = "BATCH_2024_001"
        timestamp = "2024-03-15T10:30:00"

        report = self.generator.generate_json_report(
            record_results, batch_id, timestamp
        )

        assert report["batch_id"] == batch_id
        assert report["timestamp"] == timestamp
        assert report["deviation_count"] == 1
        assert len(report["deviation_list"]) == 1
        assert report["summary"]["total_records"] == 2
        assert report["summary"]["non_compliant_count"] == 1
        assert report["summary"]["compliant_count"] == 1

    def test_generate_json_report_multiple_deviations(self):
        """测试多条偏差的 JSON 报告"""
        record_results = [
            RecordDeviationResult(record_id="R001"),
            RecordDeviationResult(record_id="R002"),
        ]

        # R001 有两条偏差
        record_results[0].add_deviation(Deviation(
            field_name="total_fee",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=">=0",
            actual_value=-100,
            severity=SeverityLevel.ERROR,
            suggestion="费用不能为负数"
        ))
        record_results[0].add_deviation(Deviation(
            field_name="insurance_payment",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=SeverityLevel.WARNING,
            suggestion="医保支付金额缺失"
        ))

        report = self.generator.generate_json_report(
            record_results, "BATCH_001", "2024-03-15T10:00:00"
        )

        assert report["deviation_count"] == 2
        assert len(report["deviation_list"]) == 2
        assert report["summary"]["non_compliant_count"] == 1

    def test_deviation_list_item_to_dict(self):
        """测试偏差清单项转换为字典"""
        item = DeviationListItem(
            field_name="test_field",
            deviation_type="domain_violation",
            expected_value="valid",
            actual_value="invalid",
            severity=8,
            suggestion="请修正"
        )

        item_dict = item.to_dict()

        assert item_dict["field_name"] == "test_field"
        assert item_dict["deviation_type"] == "domain_violation"
        assert item_dict["expected_value"] == "valid"
        assert item_dict["actual_value"] == "invalid"
        assert item_dict["severity"] == 8
        assert item_dict["suggestion"] == "请修正"

    def test_export_to_file(self, tmp_path):
        """测试 JSON 报告导出到文件"""
        record_results = [RecordDeviationResult(record_id="R001")]
        record_results[0].add_deviation(Deviation(
            field_name="test",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="ok",
            actual_value="fail",
            severity=5,
            suggestion="fix"
        ))

        report = self.generator.generate_json_report(
            record_results, "BATCH_TEST", "2024-03-15T12:00:00"
        )

        output_file = tmp_path / "test_report.json"
        self.generator.export_to_file(report, str(output_file))

        assert output_file.exists()

        import json
        with open(output_file, 'r', encoding='utf-8') as f:
            loaded = json.load(f)

        assert loaded["batch_id"] == "BATCH_TEST"
        assert loaded["deviation_count"] == 1

    def test_to_json_string(self):
        """测试 JSON 字符串转换"""
        record_results = [RecordDeviationResult(record_id="R001")]

        report = self.generator.generate_json_report(
            record_results, "BATCH_TEST", "2024-03-15T12:00:00"
        )

        json_str = self.generator.to_json_string(report)

        assert isinstance(json_str, str)
        assert "BATCH_TEST" in json_str
        assert "total_records" in json_str

    def test_compliance_rate_calculation(self):
        """测试合规率计算"""
        # 3条记录，1条有偏差
        record_results = [
            RecordDeviationResult(record_id="R001"),
            RecordDeviationResult(record_id="R002"),
            RecordDeviationResult(record_id="R003"),
        ]

        # 只有 R002 有偏差（使用 ERROR severity 以标记为不合规）
        record_results[1].add_deviation(Deviation(
            field_name="test",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="value",
            actual_value=None,
            severity=SeverityLevel.ERROR,
            suggestion="fill"
        ))

        report = self.generator.generate_json_report(
            record_results, "BATCH_TEST", "2024-03-15T12:00:00"
        )

        assert report["summary"]["total_records"] == 3
        assert report["summary"]["non_compliant_count"] == 1
        assert report["summary"]["compliant_count"] == 2
        assert abs(report["summary"]["compliance_rate"] - 2/3) < 0.01