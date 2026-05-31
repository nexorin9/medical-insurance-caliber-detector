"""
医保口径偏差检测器
对比 HIS 结算数据与官方口径规则，自动标注偏差
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from src.caliber_parser.schema import (
    CaliberFieldSchema,
    CaliberRuleSchema,
    CaliberRulesDocument,
    FieldType,
    RuleLevel,
)
from src.caliber_parser.classifier import CaliberClassifier
from src.caliber_parser.parser import CaliberParser
from src.field_mapper.models import FieldMappingConfig
from src.field_mapper.mapper import FieldMapper


class DeviationType(str, Enum):
    """偏差类型枚举"""
    DOMAIN_VIOLATION = "domain_violation"           # 定义域超限
    FORMULA_MISMATCH = "formula_mismatch"          # 计算公式差异
    MISSING_VALUE = "missing_value"                # 缺失值
    CALIBER_VERSION_DIFF = "caliber_version_diff"  # 口径版本差
    MAPPING_MISSING = "mapping_missing"           # 映射缺失
    TYPE_MISMATCH = "type_mismatch"                # 类型不匹配


class SeverityLevel(int, Enum):
    """偏差严重程度"""
    INFO = 0      # 信息级
    WARNING = 5   # 警告级
    ERROR = 8     # 错误级
    CRITICAL = 10 # 严重级


@dataclass
class Deviation:
    """单条偏差记录"""
    field_name: str
    deviation_type: DeviationType
    expected_value: Any
    actual_value: Any
    severity: int = 5
    suggestion: str = ""
    details: str = ""

    def to_dict(self) -> dict:
        return {
            "field_name": self.field_name,
            "deviation_type": self.deviation_type.value,
            "expected_value": self.expected_value,
            "actual_value": self.actual_value,
            "severity": self.severity,
            "suggestion": self.suggestion,
            "details": self.details
        }


@dataclass
class RecordDeviationResult:
    """单条记录偏差检测结果"""
    record_id: str
    deviations: list[Deviation] = field(default_factory=list)
    is_compliant: bool = True

    def add_deviation(self, deviation: Deviation):
        self.deviations.append(deviation)
        if deviation.severity >= SeverityLevel.ERROR:
            self.is_compliant = False

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "deviations": [d.to_dict() for d in self.deviations],
            "is_compliant": self.is_compliant,
            "deviation_count": len(self.deviations)
        }


class DeviationDetector:
    """偏差检测器"""

    def __init__(
        self,
        parser: CaliberParser,
        mapper: Optional[FieldMapper] = None,
        classifier: Optional[CaliberClassifier] = None
    ):
        """
        初始化偏差检测器

        Args:
            parser: 口径规则解析器
            mapper: 字段映射引擎（可选）
            classifier: 五级分类校验器（可选）
        """
        self._parser = parser
        self._mapper = mapper
        self._classifier = classifier or CaliberClassifier()
        self._caliber_doc: Optional[CaliberRulesDocument] = None

    def load_caliber_document(self, document: CaliberRulesDocument):
        """加载口径文档"""
        self._caliber_doc = document

    def detect_field_deviation(
        self,
        field_schema: CaliberFieldSchema,
        actual_value: Any
    ) -> Optional[Deviation]:
        """
        检测字段级偏差

        Args:
            field_schema: 字段 Schema 定义
            actual_value: 实际值

        Returns:
            偏差记录（无偏差时返回 None）
        """
        field_name = field_schema.field_name

        # 0. 缺失值检测（先处理 None 的情况）
        if actual_value is None:
            # 字段有默认值时，None 不算缺失
            if field_schema.default_value is not None:
                return None
            # 字段无默认值且值为 None
            return self._detect_missing_value(field_schema, actual_value)

        # 1. ENUM 类型特殊处理 - 先检查定义域而非类型
        if field_schema.field_type == FieldType.ENUM:
            if field_schema.domain is not None:
                if actual_value not in field_schema.domain:
                    severity = SeverityLevel.ERROR
                    return Deviation(
                        field_name=field_name,
                        deviation_type=DeviationType.DOMAIN_VIOLATION,
                        expected_value=self._format_domain(field_schema),
                        actual_value=actual_value,
                        severity=severity,
                        suggestion=f"值 {actual_value} 不在字段 {field_name} 的枚举定义域内",
                        details=f"枚举定义域: {field_schema.domain}"
                    )
            return None

        # 2. 类型校验（非 ENUM 类型）
        from src.caliber_parser.schema import CaliberFieldValidator
        type_valid, type_msg = CaliberFieldValidator.validate_type(field_schema, actual_value)
        if not type_valid:
            return Deviation(
                field_name=field_name,
                deviation_type=DeviationType.TYPE_MISMATCH,
                expected_value=f"类型: {field_schema.field_type}",
                actual_value=type_msg,
                severity=SeverityLevel.ERROR,
                suggestion=f"数据类型不匹配，请检查字段 {field_name} 的格式",
                details=type_msg
            )

        # 3. 定义域校验（定义域超限检测）
        domain_valid, domain_msg = CaliberFieldValidator.validate_domain(field_schema, actual_value)
        if not domain_valid:
            # 判断严重程度：超出定义域越多越严重
            severity = self._calculate_domain_severity(field_schema, actual_value)
            return Deviation(
                field_name=field_name,
                deviation_type=DeviationType.DOMAIN_VIOLATION,
                expected_value=self._format_domain(field_schema),
                actual_value=actual_value,
                severity=severity,
                suggestion=f"值 {actual_value} 超出字段 {field_name} 的定义域范围",
                details=domain_msg
            )

        # 4. 计算公式校验（如果定义了公式）
        if field_schema.formula and actual_value is not None:
            formula_deviation = self._check_formula_deviation(field_schema, actual_value)
            if formula_deviation:
                return formula_deviation

        return None

    def detect_missing_value(
        self,
        field_schema: CaliberFieldSchema,
        value: Any
    ) -> Optional[Deviation]:
        """
        检测缺失值（公开方法）

        Args:
            field_schema: 字段 Schema 定义
            value: 实际值

        Returns:
            偏差记录（无偏差时返回 None）
        """
        return self._detect_missing_value(field_schema, value)

    def detect_record_deviation(
        self,
        record: dict[str, Any],
        record_id: str,
        version: Optional[str] = None
    ) -> RecordDeviationResult:
        """
        检测单条记录的偏差

        Args:
            record: 记录数据字典
            record_id: 记录唯一标识
            version: 规则版本（可选）

        Returns:
            偏差检测结果
        """
        result = RecordDeviationResult(record_id=record_id)

        if self._caliber_doc is None:
            return result

        # 获取字段级规则
        field_rules = self._parser.get_field_rules("*", version)

        # 遍历所有字段规则，检测偏差
        for rule in self._parser.get_rules_by_version(version or "2024.1"):
            if rule.rule_level != RuleLevel.FIELD:
                continue

            if not rule.field_schemas:
                continue

            for field_schema in rule.field_schemas:
                field_name = field_schema.field_name
                if field_name not in record:
                    # 缺失值检测
                    deviation = self._detect_missing_value(field_schema, record.get(field_name))
                    if deviation:
                        result.add_deviation(deviation)
                else:
                    actual_value = record[field_name]
                    deviation = self.detect_field_deviation(field_schema, actual_value)
                    if deviation:
                        result.add_deviation(deviation)

        return result

    def _detect_missing_value(
        self,
        field_schema: CaliberFieldSchema,
        value: Any
    ) -> Optional[Deviation]:
        """
        检测缺失值

        Args:
            field_schema: 字段 Schema 定义
            value: 实际值

        Returns:
            偏差记录（无偏差时返回 None）
        """
        # 字段有默认值时，None 不算缺失
        if value is None and field_schema.default_value is not None:
            return None

        # 字段无默认值且值为 None
        if value is None:
            # 根据字段重要性判断严重程度
            severity = SeverityLevel.WARNING
            if field_schema.field_type in (FieldType.STRING, FieldType.ENUM):
                severity = SeverityLevel.INFO

            return Deviation(
                field_name=field_schema.field_name,
                deviation_type=DeviationType.MISSING_VALUE,
                expected_value=field_schema.default_value or "非空",
                actual_value=None,
                severity=severity,
                suggestion=f"字段 {field_schema.field_name} 缺失值，建议填充默认值 {field_schema.default_value}",
                details=f"字段 {field_schema.field_name} 允许的默认值为 {field_schema.default_value}"
            )

        return None

    def _calculate_domain_severity(
        self,
        field_schema: CaliberFieldSchema,
        actual_value: Any
    ) -> int:
        """
        计算定义域偏差的严重程度

        Args:
            field_schema: 字段 Schema 定义
            actual_value: 实际值

        Returns:
            严重程度分数（0-10）
        """
        if field_schema.domain is not None:
            # 枚举类型：完全不在枚举值内
            if actual_value not in field_schema.domain:
                return SeverityLevel.ERROR
        elif field_schema.domain_min is not None or field_schema.domain_max is not None:
            try:
                num_value = float(actual_value)
                # 计算超出范围的程度
                if field_schema.domain_min is not None:
                    overflow = num_value - field_schema.domain_min
                    if field_schema.domain_max is not None:
                        range_size = field_schema.domain_max - field_schema.domain_min
                        if range_size > 0:
                            overflow_ratio = abs(overflow) / range_size
                            return min(10, int(5 + overflow_ratio * 5))
                    elif num_value < field_schema.domain_min:
                        return SeverityLevel.ERROR
                if field_schema.domain_max is not None and num_value > field_schema.domain_max:
                    return SeverityLevel.ERROR
            except (ValueError, TypeError):
                return SeverityLevel.ERROR

        return SeverityLevel.WARNING

    def _format_domain(self, field_schema: CaliberFieldSchema) -> str:
        """格式化定义域描述"""
        if field_schema.domain is not None:
            return f"枚举值: {field_schema.domain}"
        elif field_schema.domain_min is not None or field_schema.domain_max is not None:
            min_val = field_schema.domain_min or "-∞"
            max_val = field_schema.domain_max or "+∞"
            return f"范围: [{min_val}, {max_val}]"
        return "有效值"

    def _check_formula_deviation(
        self,
        field_schema: CaliberFieldSchema,
        actual_value: Any
    ) -> Optional[Deviation]:
        """
        检查计算公式差异

        Args:
            field_schema: 字段 Schema 定义
            actual_value: 实际值

        Returns:
            偏差记录（无偏差时返回 None）
        """
        formula = field_schema.formula
        if not formula:
            return None

        # 目前只做简单公式校验提示，不做复杂计算验证
        # 记录公式信息供人工复核
        return Deviation(
            field_name=field_schema.field_name,
            deviation_type=DeviationType.FORMULA_MISMATCH,
            expected_value=f"公式: {formula}",
            actual_value=actual_value,
            severity=SeverityLevel.INFO,
            suggestion=f"字段 {field_schema.field_name} 存在计算公式 {formula}，请人工确认计算逻辑",
            details="公式校验需要结合业务规则进行人工复核"
        )