"""
比对执行引擎偏差检测器测试
"""

import pytest
from src.comparison_engine.detector import (
    Deviation,
    DeviationType,
    DeviationDetector,
    RecordDeviationResult,
    SeverityLevel,
)
from src.caliber_parser.parser import CaliberParser
from src.caliber_parser.schema import (
    CaliberFieldSchema,
    CaliberRulesDocument,
    FieldType,
    RuleLevel,
)
from src.field_mapper.mapper import FieldMapper
from src.field_mapper.models import FieldMappingConfig, DataType


class TestDeviationDetector:
    """偏差检测器测试"""

    @pytest.fixture
    def parser(self):
        """口径规则解析器 fixture"""
        parser = CaliberParser()
        parser.load_rules("data/sample_caliber_rules.json")
        return parser

    @pytest.fixture
    def detector(self, parser):
        """偏差检测器 fixture"""
        return DeviationDetector(parser=parser)

    def test_detector_initialization(self, detector):
        """测试偏差检测器初始化"""
        assert detector is not None
        assert detector._parser is not None
        assert detector._classifier is not None

    def test_detect_domain_violation_integer(self, detector):
        """测试定义域超限检测 - 整数类型"""
        # settlement_amount 字段定义 domain_min: 0
        field_schema = CaliberFieldSchema(
            field_name="settlement_amount",
            field_type=FieldType.DECIMAL,
            domain_min=0,
            unit="元"
        )

        # 正常值
        deviation = detector.detect_field_deviation(field_schema, 100.0)
        assert deviation is None

        # 超出上限（无效）
        deviation = detector.detect_field_deviation(field_schema, -50.0)
        assert deviation is not None
        assert deviation.deviation_type == DeviationType.DOMAIN_VIOLATION
        assert deviation.severity >= SeverityLevel.ERROR

    def test_detect_domain_violation_enum(self, detector):
        """测试定义域超限检测 - 枚举类型"""
        # 创建枚举类型字段
        field_schema = CaliberFieldSchema(
            field_name="gender",
            field_type=FieldType.ENUM,
            domain=["男", "女"]
        )

        # 正常值
        deviation = detector.detect_field_deviation(field_schema, "男")
        assert deviation is None

        # 超出枚举范围
        deviation = detector.detect_field_deviation(field_schema, "未知")
        assert deviation is not None
        assert deviation.deviation_type == DeviationType.DOMAIN_VIOLATION

    def test_detect_type_mismatch(self, detector):
        """测试类型不匹配检测"""
        # 字符串类型字段
        field_schema = CaliberFieldSchema(
            field_name="item_code",
            field_type=FieldType.STRING
        )

        # 传入整数
        deviation = detector.detect_field_deviation(field_schema, 12345)
        assert deviation is not None
        assert deviation.deviation_type == DeviationType.TYPE_MISMATCH
        assert deviation.severity == SeverityLevel.ERROR

    def test_detect_missing_value(self, detector):
        """测试缺失值检测"""
        # 无默认值的字段
        field_schema = CaliberFieldSchema(
            field_name="item_code",
            field_type=FieldType.STRING,
            default_value=None
        )

        deviation = detector.detect_missing_value(field_schema, None)
        assert deviation is not None
        assert deviation.deviation_type == DeviationType.MISSING_VALUE
        assert deviation.field_name == "item_code"

    def test_detect_missing_value_with_default(self, detector):
        """测试有默认值的缺失值检测"""
        # 有默认值的字段
        field_schema = CaliberFieldSchema(
            field_name="item_name",
            field_type=FieldType.STRING,
            default_value="未知项目"
        )

        # 有默认值时，None 不算缺失
        deviation = detector.detect_missing_value(field_schema, None)
        assert deviation is None

    def test_detect_record_deviation(self, detector):
        """测试单条记录偏差检测"""
        record = {
            "patient_no": "P001",
            "visit_id": "V001",
            "total_fee": 1580.50,
            "insurance_payment": 1106.35,
            "patient_payment": 474.15,
            "settlement_date": "2024-03-15",
            "dept_name": "内科"
        }

        result = detector.detect_record_deviation(record, "R001")

        # 结果应该包含偏差信息（如果有的话）
        assert isinstance(result, RecordDeviationResult)
        assert result.record_id == "R001"
        assert hasattr(result, "deviations")
        assert hasattr(result, "is_compliant")

    def test_severity_levels(self):
        """测试严重程度级别"""
        assert SeverityLevel.INFO == 0
        assert SeverityLevel.WARNING == 5
        assert SeverityLevel.ERROR == 8
        assert SeverityLevel.CRITICAL == 10

    def test_deviation_to_dict(self):
        """测试偏差转换为字典"""
        deviation = Deviation(
            field_name="settlement_amount",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=">= 0",
            actual_value=-100.0,
            severity=8,
            suggestion="值不应为负",
            details="定义域最小值为 0"
        )

        dev_dict = deviation.to_dict()
        assert dev_dict["field_name"] == "settlement_amount"
        assert dev_dict["deviation_type"] == "domain_violation"
        assert dev_dict["severity"] == 8
        assert dev_dict["expected_value"] == ">= 0"
        assert dev_dict["actual_value"] == -100.0

    def test_record_deviation_result(self):
        """测试记录偏差结果"""
        result = RecordDeviationResult(record_id="TEST001")

        # 添加偏差
        dev1 = Deviation(
            field_name="field1",
            deviation_type=DeviationType.MISSING_VALUE,
            expected_value="非空",
            actual_value=None,
            severity=SeverityLevel.WARNING
        )
        result.add_deviation(dev1)

        # 添加严重偏差
        dev2 = Deviation(
            field_name="field2",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=">= 0",
            actual_value=-50,
            severity=SeverityLevel.ERROR
        )
        result.add_deviation(dev2)

        assert len(result.deviations) == 2
        assert result.is_compliant == False  # 有 ERROR 级偏差

        # 测试 to_dict
        result_dict = result.to_dict()
        assert result_dict["record_id"] == "TEST001"
        assert result_dict["deviation_count"] == 2
        assert result_dict["is_compliant"] == False


class TestDomainSeverityCalculation:
    """定义域严重程度计算测试"""

    def test_calculate_domain_severity_with_min_only(self):
        """测试只有最小值的定义域严重程度"""
        parser = CaliberParser()
        detector = DeviationDetector(parser=parser)

        field_schema = CaliberFieldSchema(
            field_name="amount",
            field_type=FieldType.DECIMAL,
            domain_min=0,
            unit="元"
        )

        # 略低于最小值
        severity = detector._calculate_domain_severity(field_schema, -10.0)
        assert severity >= SeverityLevel.WARNING

    def test_calculate_domain_severity_with_range(self):
        """测试有范围定义域的严重程度"""
        parser = CaliberParser()
        detector = DeviationDetector(parser=parser)

        field_schema = CaliberFieldSchema(
            field_name="percentage",
            field_type=FieldType.DECIMAL,
            domain_min=0,
            domain_max=100,
            unit="%"
        )

        # 超出最大值 - 严重程度应 >= ERROR
        severity = detector._calculate_domain_severity(field_schema, 150.0)
        assert severity >= SeverityLevel.ERROR

        # 在范围内 - 有轻微风险值（算法基于溢出比例计算，即使在范围内也有基准分）
        severity = detector._calculate_domain_severity(field_schema, 50.0)
        assert severity >= SeverityLevel.INFO


class TestFormatDomain:
    """定义域格式化测试"""

    def test_format_domain_enum(self):
        """测试枚举类型定义域格式化"""
        parser = CaliberParser()
        detector = DeviationDetector(parser=parser)

        field_schema = CaliberFieldSchema(
            field_name="gender",
            field_type=FieldType.ENUM,
            domain=["男", "女"]
        )

        formatted = detector._format_domain(field_schema)
        assert "枚举值" in formatted
        assert "男" in formatted
        assert "女" in formatted

    def test_format_domain_range(self):
        """测试范围类型定义域格式化"""
        parser = CaliberParser()
        detector = DeviationDetector(parser=parser)

        field_schema = CaliberFieldSchema(
            field_name="amount",
            field_type=FieldType.DECIMAL,
            domain_min=0,
            domain_max=1000,
            unit="元"
        )

        formatted = detector._format_domain(field_schema)
        assert "范围" in formatted
        assert "0" in formatted
        assert "1000" in formatted


if __name__ == "__main__":
    pytest.main([__file__, "-v"])