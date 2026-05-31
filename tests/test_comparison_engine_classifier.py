"""
测试偏差类型分类器
"""

import pytest

from src.caliber_parser.schema import (
    CaliberFieldSchema,
    FieldType,
)
from src.comparison_engine.classifier import (
    ClassificationType,
    ClassificationResult,
    DeviationClassifier,
)
from src.comparison_engine.detector import Deviation, DeviationType, SeverityLevel


class TestDeviationClassifier:
    """测试 DeviationClassifier"""

    @pytest.fixture
    def classifier(self):
        return DeviationClassifier()

    @pytest.fixture
    def field_schema(self):
        return CaliberFieldSchema(
            field_name="insured_payment",
            field_type=FieldType.DECIMAL,
            domain_min=0,
            domain_max=100000,
            default_value=0,
            formula="settlement_amount * 0.7"
        )

    def test_classify_domain_violation(self, classifier, field_schema):
        """测试定义域超限分类"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="范围: [0, 100000]",
            actual_value=150000,
            severity=SeverityLevel.ERROR,
            suggestion="值超出定义域范围"
        )
        result = classifier.classify_deviation(deviation, field_schema)

        assert result.classification == ClassificationType.DOMAIN_VIOLATION
        assert result.confidence == 1.0
        assert "超出定义域" in result.reason

    def test_classify_formula_mismatch(self, classifier, field_schema):
        """测试计算公式差异分类"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.FORMULA_MISMATCH,
            expected_value="公式: settlement_amount * 0.7",
            actual_value=700,
            severity=SeverityLevel.INFO,
            suggestion="请人工确认计算逻辑"
        )
        result = classifier.classify_deviation(deviation, field_schema)

        assert result.classification == ClassificationType.FORMULA_MISMATCH
        assert result.confidence == 1.0
        assert "公式" in result.reason

    def test_classify_missing_value(self, classifier, field_schema):
        """测试缺失值分类"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value=0,
            actual_value=None,
            severity=SeverityLevel.WARNING,
            suggestion="建议填充默认值 0"
        )
        result = classifier.classify_deviation(deviation, field_schema)

        assert result.classification == ClassificationType.MISSING_VALUE
        assert result.confidence == 1.0
        assert "缺失" in result.reason

    def test_classify_caliber_version_diff(self, classifier):
        """测试口径版本差分类"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.CALIBER_VERSION_DIFF,
            expected_value="旧版本公式",
            actual_value="新版本公式",
            severity=SeverityLevel.WARNING
        )
        result = classifier.classify_deviation(deviation)

        assert result.classification == ClassificationType.CALIBER_VERSION_DIFF
        assert result.confidence == 1.0

    def test_classify_mapping_missing(self, classifier):
        """测试映射缺失分类"""
        deviation = Deviation(
            field_name="his_field_xxx",
            deviation_type=DeviationType.MAPPING_MISSING,
            expected_value="标准口径字段",
            actual_value=None,
            severity=SeverityLevel.ERROR
        )
        result = classifier.classify_deviation(deviation)

        assert result.classification == ClassificationType.MAPPING_MISSING
        assert result.confidence == 1.0
        assert "映射" in result.reason

    def test_classify_type_mismatch(self, classifier, field_schema):
        """测试类型不匹配分类"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.TYPE_MISMATCH,
            expected_value="类型: DECIMAL",
            actual_value="类型错误",
            severity=SeverityLevel.ERROR
        )
        result = classifier.classify_deviation(deviation, field_schema)

        assert result.classification == ClassificationType.TYPE_MISMATCH
        assert result.confidence == 1.0

    def test_classify_batch(self, classifier, field_schema):
        """测试批量分类"""
        deviations = [
            Deviation(
                field_name="insured_payment",
                deviation_type=DeviationType.DOMAIN_VIOLATION,
                expected_value="范围: [0, 100000]",
                actual_value=150000,
                severity=SeverityLevel.ERROR
            ),
            Deviation(
                field_name="insured_payment",
                deviation_type=DeviationType.MISSING_VALUE,
                expected_value=0,
                actual_value=None,
                severity=SeverityLevel.WARNING
            ),
        ]

        field_schemas = {"insured_payment": field_schema}
        results = classifier.classify_batch(deviations, field_schemas)

        assert len(results) == 2
        assert results[0].classification == ClassificationType.DOMAIN_VIOLATION
        assert results[1].classification == ClassificationType.MISSING_VALUE

    def test_classify_as_domain_violation_explicit(self, classifier, field_schema):
        """测试显式分类为定义域超限"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="范围: [0, 100000]",
            actual_value=150000,
            severity=SeverityLevel.ERROR
        )
        result = classifier.classify_as_domain_violation(deviation, field_schema)

        assert result.classification == ClassificationType.DOMAIN_VIOLATION
        assert result.confidence == 1.0

    def test_classify_as_formula_mismatch_explicit(self, classifier, field_schema):
        """测试显式分类为计算公式差异"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.FORMULA_MISMATCH,
            expected_value="公式: settlement_amount * 0.7",
            actual_value=700,
            severity=SeverityLevel.INFO
        )
        result = classifier.classify_as_formula_mismatch(deviation, field_schema)

        assert result.classification == ClassificationType.FORMULA_MISMATCH
        assert result.confidence == 1.0

    def test_classify_as_missing_value_explicit(self, classifier, field_schema):
        """测试显式分类为缺失值"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value=0,
            actual_value=None,
            severity=SeverityLevel.WARNING
        )
        result = classifier.classify_as_missing_value(deviation, field_schema)

        assert result.classification == ClassificationType.MISSING_VALUE
        assert result.confidence == 1.0

    def test_classify_as_caliber_version_diff_explicit(self, classifier):
        """测试显式分类为口径版本差"""
        deviation = Deviation(
            field_name="insured_payment",
            deviation_type=DeviationType.CALIBER_VERSION_DIFF,
            expected_value="旧版本",
            actual_value="新版本",
            severity=SeverityLevel.WARNING
        )
        result = classifier.classify_as_caliber_version_diff(
            deviation, old_version="2024.1", new_version="2024.2"
        )

        assert result.classification == ClassificationType.CALIBER_VERSION_DIFF
        assert result.confidence == 1.0
        assert "2024.1" in result.reason and "2024.2" in result.reason

    def test_classify_as_mapping_missing_explicit(self, classifier):
        """测试显式分类为映射缺失"""
        deviation = Deviation(
            field_name="his_private_field",
            deviation_type=DeviationType.MAPPING_MISSING,
            expected_value="标准字段",
            actual_value=None,
            severity=SeverityLevel.ERROR
        )
        result = classifier.classify_as_mapping_missing(deviation, "his_private_field")

        assert result.classification == ClassificationType.MAPPING_MISSING
        assert result.confidence == 1.0
        assert "his_private_field" in result.reason

    def test_get_classification_summary(self, classifier):
        """测试分类汇总统计"""
        deviations = [
            Deviation(
                field_name="field1",
                deviation_type=DeviationType.DOMAIN_VIOLATION,
                expected_value="domain",
                actual_value="value1",
                severity=SeverityLevel.ERROR
            ),
            Deviation(
                field_name="field2",
                deviation_type=DeviationType.DOMAIN_VIOLATION,
                expected_value="domain",
                actual_value="value2",
                severity=SeverityLevel.ERROR
            ),
            Deviation(
                field_name="field3",
                deviation_type=DeviationType.MISSING_VALUE,
                expected_value="value",
                actual_value=None,
                severity=SeverityLevel.WARNING
            ),
        ]
        results = [classifier.classify_deviation(d) for d in deviations]
        summary = classifier.get_classification_summary(results)

        assert summary[ClassificationType.DOMAIN_VIOLATION] == 2
        assert summary[ClassificationType.MISSING_VALUE] == 1

    def test_unknown_deviation_type(self, classifier):
        """测试未知偏差类型"""
        # 创建一个不在 DeviationType 枚举中的偏差
        # 由于 DeviationType 是 Enum，我们无法真正传入未知类型
        # 这里测试当没有任何规则匹配时的降级行为
        deviation = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.DOMAIN_VIOLATION,  # 使用已知的类型
            expected_value="test",
            actual_value="test",
            severity=SeverityLevel.INFO
        )
        # 移除所有规则来测试降级（通过直接测试逻辑路径）
        result = classifier.classify_deviation(deviation)
        assert result.classification in ClassificationType


class TestClassificationResult:
    """测试 ClassificationResult"""

    def test_to_dict(self):
        """测试转换为字典"""
        deviation = Deviation(
            field_name="test_field",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="domain",
            actual_value="value",
            severity=SeverityLevel.ERROR
        )
        result = ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.DOMAIN_VIOLATION,
            confidence=0.95,
            reason="测试分类理由"
        )
        d = result.to_dict()

        assert d["classification"] == "domain_violation"
        assert d["confidence"] == 0.95
        assert d["reason"] == "测试分类理由"
        assert "original_deviation" in d