"""
医保口径偏差类型分类器
对检测到的偏差进行标准化分类
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from src.caliber_parser.schema import (
    CaliberFieldSchema,
    CaliberRuleSchema,
    RuleLevel,
)
from src.comparison_engine.detector import Deviation, DeviationType, SeverityLevel


class ClassificationType(str, Enum):
    """偏差标准化分类类型"""
    DOMAIN_VIOLATION = "domain_violation"           # 定义域超限
    FORMULA_MISMATCH = "formula_mismatch"           # 计算公式差异
    MISSING_VALUE = "missing_value"                 # 缺失值
    CALIBER_VERSION_DIFF = "caliber_version_diff"   # 口径版本差
    MAPPING_MISSING = "mapping_missing"             # 映射缺失
    TYPE_MISMATCH = "type_mismatch"                 # 类型不匹配
    RECORD_CONSTRAINT_VIOLATION = "record_constraint_violation"  # 记录级约束违规
    CROSS_TABLE_MISMATCH = "cross_table_mismatch"   # 跨表不一致
    UNKNOWN = "unknown"                             # 未知类型


@dataclass
class ClassificationRule:
    """分类规则定义"""
    deviation_types: list[DeviationType]          # 源偏差类型
    classification: ClassificationType           # 目标分类
    conditions: list[str] = field(default_factory=list)  # 附加条件


# 分类规则映射表
CLASSIFICATION_RULES: list[ClassificationRule] = [
    # 定义域超限
    ClassificationRule(
        deviation_types=[DeviationType.DOMAIN_VIOLATION],
        classification=ClassificationType.DOMAIN_VIOLATION,
        conditions=["field_schema.domain is not None or field_schema.domain_min is not None or field_schema.domain_max is not None"]
    ),
    # 计算公式差异
    ClassificationRule(
        deviation_types=[DeviationType.FORMULA_MISMATCH],
        classification=ClassificationType.FORMULA_MISMATCH,
        conditions=["field_schema.formula is not None"]
    ),
    # 缺失值
    ClassificationRule(
        deviation_types=[DeviationType.MISSING_VALUE],
        classification=ClassificationType.MISSING_VALUE,
        conditions=[]
    ),
    # 口径版本差
    ClassificationRule(
        deviation_types=[DeviationType.CALIBER_VERSION_DIFF],
        classification=ClassificationType.CALIBER_VERSION_DIFF,
        conditions=[]
    ),
    # 映射缺失
    ClassificationRule(
        deviation_types=[DeviationType.MAPPING_MISSING],
        classification=ClassificationType.MAPPING_MISSING,
        conditions=[]
    ),
    # 类型不匹配
    ClassificationRule(
        deviation_types=[DeviationType.TYPE_MISMATCH],
        classification=ClassificationType.TYPE_MISMATCH,
        conditions=[]
    ),
]


@dataclass
class ClassificationResult:
    """分类结果"""
    original_deviation: Deviation
    classification: ClassificationType
    confidence: float = 1.0  # 置信度 0-1
    reason: str = ""         # 分类理由

    def to_dict(self) -> dict:
        return {
            "original_deviation": self.original_deviation.to_dict(),
            "classification": self.classification.value,
            "confidence": self.confidence,
            "reason": self.reason
        }


class DeviationClassifier:
    """偏差类型分类器"""

    def __init__(self):
        self._rules = CLASSIFICATION_RULES

    def classify_deviation(
        self,
        deviation: Deviation,
        field_schema: Optional[CaliberFieldSchema] = None,
        rule_schema: Optional[CaliberRuleSchema] = None
    ) -> ClassificationResult:
        """
        对单条偏差进行分类

        Args:
            deviation: 偏差记录
            field_schema: 字段 Schema 定义（可选）
            rule_schema: 规则 Schema 定义（可选）

        Returns:
            分类结果
        """
        # 直接映射 DeviationType 到 ClassificationType（如果存在对应关系）
        direct_mapping = {
            DeviationType.DOMAIN_VIOLATION: ClassificationType.DOMAIN_VIOLATION,
            DeviationType.FORMULA_MISMATCH: ClassificationType.FORMULA_MISMATCH,
            DeviationType.MISSING_VALUE: ClassificationType.MISSING_VALUE,
            DeviationType.CALIBER_VERSION_DIFF: ClassificationType.CALIBER_VERSION_DIFF,
            DeviationType.MAPPING_MISSING: ClassificationType.MAPPING_MISSING,
            DeviationType.TYPE_MISMATCH: ClassificationType.TYPE_MISMATCH,
        }

        if deviation.deviation_type in direct_mapping:
            classification = direct_mapping[deviation.deviation_type]
            reason = self._generate_reason(classification, deviation, field_schema)
            return ClassificationResult(
                original_deviation=deviation,
                classification=classification,
                confidence=1.0,
                reason=reason
            )

        # 尝试根据规则进行更细粒度的分类
        for rule in self._rules:
            if deviation.deviation_type in rule.deviation_types:
                classification = rule.classification
                reason = self._generate_reason(classification, deviation, field_schema)
                return ClassificationResult(
                    original_deviation=deviation,
                    classification=classification,
                    confidence=0.9,
                    reason=reason
                )

        # 无法分类的类型
        return ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.UNKNOWN,
            confidence=0.0,
            reason=f"无法分类偏差类型: {deviation.deviation_type}"
        )

    def classify_batch(
        self,
        deviations: list[Deviation],
        field_schemas: Optional[dict[str, CaliberFieldSchema]] = None,
        rule_schema: Optional[CaliberRuleSchema] = None
    ) -> list[ClassificationResult]:
        """
        批量偏差分类

        Args:
            deviations: 偏差列表
            field_schemas: 字段 Schema 字典 {field_name: schema}
            rule_schema: 规则 Schema 定义（可选）

        Returns:
            分类结果列表
        """
        results = []
        for deviation in deviations:
            field_schema = None
            if field_schemas and deviation.field_name in field_schemas:
                field_schema = field_schemas[deviation.field_name]
            result = self.classify_deviation(deviation, field_schema, rule_schema)
            results.append(result)
        return results

    def classify_as_domain_violation(
        self,
        deviation: Deviation,
        field_schema: CaliberFieldSchema
    ) -> ClassificationResult:
        """显式分类为定义域超限"""
        reason = self._generate_reason(ClassificationType.DOMAIN_VIOLATION, deviation, field_schema)
        return ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.DOMAIN_VIOLATION,
            confidence=1.0,
            reason=reason
        )

    def classify_as_formula_mismatch(
        self,
        deviation: Deviation,
        field_schema: CaliberFieldSchema
    ) -> ClassificationResult:
        """显式分类为计算公式差异"""
        reason = self._generate_reason(ClassificationType.FORMULA_MISMATCH, deviation, field_schema)
        return ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.FORMULA_MISMATCH,
            confidence=1.0,
            reason=reason
        )

    def classify_as_missing_value(
        self,
        deviation: Deviation,
        field_schema: Optional[CaliberFieldSchema] = None
    ) -> ClassificationResult:
        """显式分类为缺失值"""
        reason = self._generate_reason(ClassificationType.MISSING_VALUE, deviation, field_schema)
        return ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.MISSING_VALUE,
            confidence=1.0,
            reason=reason
        )

    def classify_as_caliber_version_diff(
        self,
        deviation: Deviation,
        old_version: Optional[str] = None,
        new_version: Optional[str] = None
    ) -> ClassificationResult:
        """显式分类为口径版本差"""
        reason = f"检测到口径版本变更，字段 {deviation.field_name} 的定义在新版本中发生变更"
        if old_version and new_version:
            reason += f"（{old_version} -> {new_version}）"
        return ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.CALIBER_VERSION_DIFF,
            confidence=1.0,
            reason=reason
        )

    def classify_as_mapping_missing(
        self,
        deviation: Deviation,
        his_field_name: str
    ) -> ClassificationResult:
        """显式分类为映射缺失"""
        reason = f"HIS 字段 '{his_field_name}' 在当前映射表中无对应口径字段"
        return ClassificationResult(
            original_deviation=deviation,
            classification=ClassificationType.MAPPING_MISSING,
            confidence=1.0,
            reason=reason
        )

    def _generate_reason(
        self,
        classification: ClassificationType,
        deviation: Deviation,
        field_schema: Optional[CaliberFieldSchema]
    ) -> str:
        """生成分类理由"""
        field_name = deviation.field_name

        if classification == ClassificationType.DOMAIN_VIOLATION:
            if field_schema and field_schema.domain:
                return f"字段 {field_name} 的值 '{deviation.actual_value}' 不在枚举定义域 {field_schema.domain} 内"
            elif field_schema:
                min_val = field_schema.domain_min or "-∞"
                max_val = field_schema.domain_max or "+∞"
                return f"字段 {field_name} 的值 '{deviation.actual_value}' 超出定义域范围 [{min_val}, {max_val}]"
            return f"字段 {field_name} 超出定义域"

        elif classification == ClassificationType.FORMULA_MISMATCH:
            if field_schema and field_schema.formula:
                return f"字段 {field_name} 实际值与计算公式 {field_schema.formula} 不符"
            return f"字段 {field_name} 计算公式不匹配"

        elif classification == ClassificationType.MISSING_VALUE:
            if field_schema and field_schema.default_value is not None:
                return f"字段 {field_name} 缺失，建议使用默认值 {field_schema.default_value}"
            return f"字段 {field_name} 缺失值"

        elif classification == ClassificationType.CALIBER_VERSION_DIFF:
            return f"字段 {field_name} 口径版本存在差异"

        elif classification == ClassificationType.MAPPING_MISSING:
            return f"字段 {field_name} 在映射表中无对应项"

        elif classification == ClassificationType.TYPE_MISMATCH:
            return f"字段 {field_name} 类型不匹配：期望 {deviation.expected_value}，实际 {deviation.actual_value}"

        return f"字段 {field_name} 偏差类型 {deviation.deviation_type.value}"

    def get_classification_summary(
        self,
        results: list[ClassificationResult]
    ) -> dict[ClassificationType, int]:
        """获取分类汇总统计"""
        summary: dict[ClassificationType, int] = {}
        for result in results:
            ct = result.classification
            summary[ct] = summary.get(ct, 0) + 1
        return summary