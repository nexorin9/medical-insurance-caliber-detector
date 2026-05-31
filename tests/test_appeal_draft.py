"""
申诉材料草稿生成器测试
"""

import pytest
from datetime import datetime

from src.report_generator.appeal_draft import AppealDraftGenerator, AppealSection
from src.comparison_engine.detector import Deviation, RecordDeviationResult, SeverityLevel
from src.comparison_engine.classifier import ClassificationType


class TestAppealDraftGenerator:
    """申诉材料草稿生成器测试"""

    def setup_method(self):
        """测试前准备"""
        self.generator = AppealDraftGenerator(
            caliber_doc_title="医保结算口径规范（2024版）"
        )

    def _create_sample_deviation(
        self,
        field_name: str = "invoice_amount",
        dev_type: str = "domain_violation",
        expected_value: float = 1000.0,
        actual_value: float = 1200.0
    ) -> Deviation:
        """创建测试用偏差对象"""
        return Deviation(
            field_name=field_name,
            deviation_type=ClassificationType.DOMAIN_VIOLATION if dev_type == "domain_violation" else ClassificationType.MISSING_VALUE,
            expected_value=expected_value,
            actual_value=actual_value,
            severity=5,
            details=f"字段 {field_name} 偏差",
            suggestion="请核查"
        )

    def _create_sample_record(
        self,
        record_id: str = "INV001",
        is_compliant: bool = False,
        deviations: list = None
    ) -> RecordDeviationResult:
        """创建测试用记录偏差结果"""
        if deviations is None:
            deviations = [self._create_sample_deviation()]
        return RecordDeviationResult(
            record_id=record_id,
            is_compliant=is_compliant,
            deviations=deviations
        )

    def test_generate_appeal_draft(self):
        """测试生成申诉材料草稿"""
        records = [
            self._create_sample_record("INV001", False, [
                self._create_sample_deviation("invoice_amount", "domain_violation", 1000.0, 1200.0)
            ]),
            self._create_sample_record("INV002", False, [
                self._create_sample_deviation("payment_date", "missing_value", None, "2024-01-15")
            ])
        ]

        content = self.generator.generate_appeal_draft(
            records, "BATCH001", operator="张三", department="医保办"
        )

        # 验证包含关键段落
        assert "医保结算口径差异申诉材料" in content
        assert "BATCH001" in content
        assert "申诉事由" in content
        assert "差异描述" in content
        assert "归因说明" in content
        assert "参考依据" in content
        assert "附件清单" in content
        assert "张三" in content
        assert "医保办" in content

    def test_generate_appeal_draft_with_compliant_records(self):
        """测试全部合规记录（无偏差）"""
        records = [
            self._create_sample_record("INV001", True, [])
        ]

        content = self.generator.generate_appeal_draft(
            records, "BATCH002"
        )

        # 仍包含标题和基础结构
        assert "医保结算口径差异申诉材料" in content
        assert "BATCH002" in content
        assert "差异描述" in content

    def test_generate_appeal_draft_multiple_deviations(self):
        """测试单条记录多个偏差"""
        deviations = [
            self._create_sample_deviation("invoice_amount", "domain_violation", 1000.0, 1200.0),
            self._create_sample_deviation("payment_date", "missing_value", None, "2024-01-15"),
            self._create_sample_deviation("insurance_code", "mapping_missing", "INS001", None)
        ]
        records = [
            self._create_sample_record("INV003", False, deviations)
        ]

        content = self.generator.generate_appeal_draft(records, "BATCH003")

        # 验证包含所有偏差类型
        assert "定义域超限" in content
        assert "缺失值" in content
        assert "映射缺失" in content

    def test_attribution_templates_for_each_type(self):
        """测试各类偏差类型的归因模板"""
        dev_types = [
            ClassificationType.DOMAIN_VIOLATION,
            ClassificationType.FORMULA_MISMATCH,
            ClassificationType.MISSING_VALUE,
            ClassificationType.CALIBER_VERSION_DIFF,
            ClassificationType.MAPPING_MISSING,
        ]

        for dev_type in dev_types:
            deviation = Deviation(
                field_name="test_field",
                deviation_type=dev_type,
                expected_value="标准值",
                actual_value="实际值",
                severity=5,
                details="测试",
                suggestion="测试建议"
            )
            record = RecordDeviationResult(
                record_id="TEST001",
                is_compliant=False,
                deviations=[deviation]
            )

            content = self.generator.generate_appeal_draft([record], "BATCH_TEST")

            # 验证归因说明包含特定内容
            assert "归因说明" in content
            assert "test_field" in content

    def test_format_deviation_type(self):
        """测试偏差类型格式化"""
        test_cases = [
            ("domain_violation", "定义域超限"),
            ("formula_mismatch", "计算公式差异"),
            ("missing_value", "缺失值"),
            ("caliber_version_diff", "口径版本差"),
            ("mapping_missing", "映射缺失"),
            ("type_mismatch", "类型不匹配"),
            ("unknown_type", "unknown_type")
        ]

        for dev_type, expected in test_cases:
            result = self.generator._format_deviation_type(dev_type)
            assert result == expected

    def test_export_to_file(self, tmp_path):
        """测试导出到文件"""
        content = "# 测试标题\n\n这是测试内容。"
        output_path = tmp_path / "appeal_draft.md"

        self.generator.export_to_file(content, str(output_path))

        # 验证文件存在且内容正确
        assert output_path.exists()
        assert output_path.read_text(encoding='utf-8') == content

    def test_to_markdown_string(self):
        """测试转换为 Markdown 字符串"""
        content = "# 测试标题\n\n这是测试内容。"
        result = self.generator.to_markdown_string(content)
        assert result == content

    def test_title_format(self):
        """测试标题格式"""
        content = self.generator._generate_title("BATCH999")
        assert "BATCH999" in content
        assert "申诉材料" in content

    def test_reference_format(self):
        """测试参考依据格式"""
        content = self.generator._generate_reference()
        assert "参考依据" in content
        assert "医保结算口径规范（2024版）" in content

    def test_signature_format(self):
        """测试签署信息格式"""
        content = self.generator._generate_signatures("李四", "医务部")
        assert "李四" in content
        assert "医务部" in content
        assert "填报日期" in content

    def test_empty_records_handling(self):
        """测试空记录列表处理"""
        content = self.generator.generate_appeal_draft([], "BATCH_EMPTY")
        assert "BATCH_EMPTY" in content
        assert "差异描述" in content

    def test_appeal_draft_structure_complete(self):
        """测试申诉材料结构完整性"""
        records = [
            self._create_sample_record("INV001", False, [
                self._create_sample_deviation("amount", "domain_violation", 100.0, 200.0)
            ])
        ]

        content = self.generator.generate_appeal_draft(
            records, "BATCH_STRUCTURE",
            operator="王五",
            department="信息科"
        )

        sections = content.split("\n\n---\n\n")
        assert len(sections) >= 6  # 至少6个主要段落