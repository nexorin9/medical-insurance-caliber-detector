"""
测试 HTML 报告生成器
"""

import os
import pytest
from src.report_generator.html_report import HtmlReportGenerator
from src.comparison_engine.detector import (
    Deviation,
    DeviationType,
    RecordDeviationResult,
    SeverityLevel
)


class TestHtmlReportGenerator:
    """HTML 报告生成器测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.generator = HtmlReportGenerator()

    def test_generate_html_report_basic(self):
        """测试基本 HTML 报告生成"""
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
            suggestion="费用不能为负数",
            details="费用超出允许范围"
        )
        record_results[0].add_deviation(deviation1)

        batch_id = "BATCH_2024_001"
        timestamp = "2024-03-15T10:30:00"

        html = self.generator.generate_html_report(
            record_results, batch_id, timestamp
        )

        assert isinstance(html, str)
        assert "BATCH_2024_001" in html
        assert "2024-03-15T10:30:00" in html
        assert "total_fee" in html
        assert "定义域超限" in html
        assert "总记录数" in html

    def test_generate_html_report_no_deviations(self):
        """测试无偏差情况下的 HTML 报告"""
        record_results = [
            RecordDeviationResult(record_id="R001"),
            RecordDeviationResult(record_id="R002"),
        ]

        # 无偏差
        html = self.generator.generate_html_report(
            record_results, "BATCH_CLEAN", "2024-03-15T12:00:00"
        )

        assert "BATCH_CLEAN" in html
        # 无偏差时应该显示"所有记录均符合医保口径规范"
        assert "所有记录均符合" in html or "合规" in html

    def test_generate_html_report_multiple_deviations(self):
        """测试多条偏差的 HTML 报告"""
        record_results = [
            RecordDeviationResult(record_id="R001"),
        ]

        # R001 有两条偏差
        record_results[0].add_deviation(Deviation(
            field_name="total_fee",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=">=0",
            actual_value=-100,
            severity=SeverityLevel.ERROR,
            suggestion="修正费用"
        ))
        record_results[0].add_deviation(Deviation(
            field_name="insurance_payment",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=SeverityLevel.WARNING,
            suggestion="补充医保支付金额"
        ))

        html = self.generator.generate_html_report(
            record_results, "BATCH_MULTI", "2024-03-15T10:00:00"
        )

        assert "BATCH_MULTI" in html
        assert "total_fee" in html
        assert "insurance_payment" in html

    def test_generate_html_report_to_file(self, tmp_path):
        """测试 HTML 报告导出到文件"""
        record_results = [RecordDeviationResult(record_id="R001")]
        record_results[0].add_deviation(Deviation(
            field_name="test_field",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="valid",
            actual_value="invalid",
            severity=SeverityLevel.ERROR,
            suggestion="fix this"
        ))

        output_file = tmp_path / "test_report.html"

        self.generator.generate_html_report_to_file(
            record_results, "BATCH_FILE", "2024-03-15T12:00:00",
            str(output_file)
        )

        assert output_file.exists()

        with open(output_file, 'r', encoding='utf-8') as f:
            content = f.read()

        assert "BATCH_FILE" in content
        assert "test_field" in content

    def test_format_deviation_type(self):
        """测试偏差类型格式化"""
        assert self.generator._format_deviation_type("domain_violation") == "定义域超限"
        assert self.generator._format_deviation_type("formula_mismatch") == "计算公式差异"
        assert self.generator._format_deviation_type("missing_value") == "缺失值"
        # 未知类型应该原样返回
        assert self.generator._format_deviation_type("unknown_type") == "unknown_type"

    def test_html_contains_severity_badge(self):
        """测试 HTML 中包含严重程度标记"""
        record_results = [RecordDeviationResult(record_id="R001")]
        record_results[0].add_deviation(Deviation(
            field_name="test",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="ok",
            actual_value="fail",
            severity=SeverityLevel.ERROR,
            suggestion="fix"
        ))

        html = self.generator.generate_html_report(
            record_results, "BATCH_TEST", "2024-03-15T12:00:00"
        )

        # 检查严重程度标记类
        assert "severity-badge" in html
        assert "severity-8" in html  # ERROR level

    def test_html_contains_compliance_info(self):
        """测试 HTML 中包含合规信息"""
        record_results = [
            RecordDeviationResult(record_id="R001"),
            RecordDeviationResult(record_id="R002"),
        ]

        record_results[0].add_deviation(Deviation(
            field_name="test",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="value",
            actual_value=None,
            severity=SeverityLevel.ERROR,
            suggestion="fill"
        ))

        html = self.generator.generate_html_report(
            record_results, "BATCH_TEST", "2024-03-15T12:00:00"
        )

        # 应该显示总记录数
        assert "总记录数" in html
        assert "2" in html
        # 应该显示不合规记录数
        assert "不合规记录" in html
        assert "1" in html