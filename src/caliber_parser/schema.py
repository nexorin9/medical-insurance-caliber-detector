"""
医保口径规则 JSON Schema 定义
五级分类体系：字段级/记录级/聚合级/跨表级/版本级
"""

from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class FieldType(str, Enum):
    """字段数据类型"""
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    DATE = "date"
    DATETIME = "datetime"
    BOOLEAN = "boolean"
    ENUM = "enum"


class RuleLevel(str, Enum):
    """规则级别 - 五级分类"""
    FIELD = "field"  # 字段级：单字段定义域
    RECORD = "record"  # 记录级：同一记录内字段关联
    AGGREGATION = "aggregation"  # 聚合级：统计口径
    CROSS_TABLE = "cross_table"  # 跨表级：多表交叉
    VERSION = "version"  # 版本级：口径版本变更


class CaliberFieldSchema(BaseModel):
    """口径字段 Schema"""
    field_name: str = Field(..., description="字段名", min_length=1)
    field_type: FieldType = Field(..., description="字段数据类型")
    domain: Optional[list[Any]] = Field(default=None, description="定义域（允许的值列表）")
    domain_min: Optional[float] = Field(default=None, description="定义域最小值（数值类型）")
    domain_max: Optional[float] = Field(default=None, description="定义域最大值（数值类型）")
    formula: Optional[str] = Field(default=None, description="计算公式（如 SQL 表达式）")
    default_value: Optional[Any] = Field(default=None, description="默认值")
    unit: Optional[str] = Field(default=None, description="单位（如 元、%、次）")
    description: Optional[str] = Field(default=None, description="字段说明")
    metadata: dict[str, Any] = Field(default_factory=dict, description="元数据")

    @field_validator("field_name")
    @classmethod
    def validate_field_name(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("字段名不能为空")
        return v.strip()

    def model_post_init(self, __context) -> None:
        if self.domain and (self.domain_min is not None or self.domain_max is not None):
            raise ValueError("定义域不能同时指定 domain 和 domain_min/domain_max")


class CaliberRuleSchema(BaseModel):
    """口径规则 Schema - 五级分类体系"""
    rule_id: str = Field(..., description="规则ID", min_length=1)
    rule_level: RuleLevel = Field(..., description="规则级别")
    rule_name: str = Field(..., description="规则名称")
    description: Optional[str] = Field(default=None, description="规则描述")
    version: str = Field(..., description="规则版本")
    effective_date: date = Field(..., description="生效日期")
    expiration_date: Optional[date] = Field(default=None, description="失效日期")

    # 字段级规则
    field_schemas: Optional[list[CaliberFieldSchema]] = Field(default=None, description="字段定义列表")

    # 记录级规则
    record_constraints: Optional[list[str]] = Field(default=None, description="记录级约束条件")

    # 聚合级规则
    aggregation_rules: Optional[dict[str, Any]] = Field(default=None, description="聚合规则（如 SUM、COUNT、AVG）")

    # 跨表级规则
    cross_table_rules: Optional[list[dict[str, Any]]] = Field(default=None, description="跨表关联规则")

    # 版本级规则
    version_changes: Optional[list[dict[str, Any]]] = Field(default=None, description="版本变更记录")

    # 关联字段（用于跨表/记录级）
    related_fields: Optional[list[str]] = Field(default=None, description="关联字段列表")

    metadata: dict[str, Any] = Field(default_factory=dict, description="元数据")

    @field_validator("rule_id")
    @classmethod
    def validate_rule_id(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("规则ID不能为空")
        return v.strip()

    @field_validator("expiration_date")
    @classmethod
    def validate_expiration_date(cls, v: Optional[date], info) -> Optional[date]:
        effective_date = info.data.get("effective_date")
        if v is not None and effective_date is not None and v < effective_date:
            raise ValueError("失效日期不能早于生效日期")
        return v

    def model_post_init(self, __context) -> None:
        level = self.rule_level
        if level == RuleLevel.FIELD and not self.field_schemas:
            raise ValueError("字段级规则必须包含 field_schemas")
        elif level == RuleLevel.RECORD and not self.record_constraints:
            raise ValueError("记录级规则必须包含 record_constraints")
        elif level == RuleLevel.AGGREGATION and not self.aggregation_rules:
            raise ValueError("聚合级规则必须包含 aggregation_rules")
        elif level == RuleLevel.CROSS_TABLE and not self.cross_table_rules:
            raise ValueError("跨表级规则必须包含 cross_table_rules")
        elif level == RuleLevel.VERSION and not self.version_changes:
            raise ValueError("版本级规则必须包含 version_changes")
        # Validate that required collections have at least one item
        if level == RuleLevel.FIELD and self.field_schemas is not None and len(self.field_schemas) == 0:
            raise ValueError("字段级规则必须包含至少一个字段定义")
        if level == RuleLevel.RECORD and self.record_constraints is not None and len(self.record_constraints) == 0:
            raise ValueError("记录级规则必须包含至少一个约束条件")


class CaliberRulesDocument(BaseModel):
    """口径规则文档 - 包含多条规则"""
    document_id: str = Field(..., description="文档ID")
    document_name: str = Field(..., description="文档名称")
    publisher: str = Field(..., description="发布机构（如 国家医疗保障局）")
    publish_date: date = Field(..., description="发布日期")
    rules: list[CaliberRuleSchema] = Field(..., description="规则列表", min_length=1)

    def get_rules_by_level(self, level: RuleLevel) -> list[CaliberRuleSchema]:
        """按级别筛选规则"""
        return [r for r in self.rules if r.rule_level == level]

    def get_active_rules(self, as_of_date: Optional[date] = None) -> list[CaliberRuleSchema]:
        """获取指定日期有效的规则"""
        if as_of_date is None:
            as_of_date = date.today()
        return [
            r for r in self.rules
            if r.effective_date <= as_of_date
            and (r.expiration_date is None or r.expiration_date >= as_of_date)
        ]


class CaliberFieldValidator:
    """字段级规则验证器"""

    @staticmethod
    def validate_domain(field_schema: CaliberFieldSchema, value: Any) -> tuple[bool, Optional[str]]:
        """验证值是否在定义域内"""
        if field_schema.domain is not None:
            if value not in field_schema.domain:
                return False, f"值 {value} 不在定义域 {field_schema.domain} 内"
        if field_schema.domain_min is not None or field_schema.domain_max is not None:
            if field_schema.field_type in (FieldType.INTEGER, FieldType.DECIMAL):
                try:
                    num_value = float(value)
                    if field_schema.domain_min is not None and num_value < field_schema.domain_min:
                        return False, f"值 {value} 小于最小值 {field_schema.domain_min}"
                    if field_schema.domain_max is not None and num_value > field_schema.domain_max:
                        return False, f"值 {value} 大于最大值 {field_schema.domain_max}"
                except (TypeError, ValueError):
                    return False, f"值 {value} 无法转换为数值类型"
        return True, None

    @staticmethod
    def validate_type(field_schema: CaliberFieldSchema, value: Any) -> tuple[bool, Optional[str]]:
        """验证数据类型"""
        if value is None:
            return True, None
        field_type = field_schema.field_type
        if field_type == FieldType.STRING:
            return (True, None) if isinstance(value, str) else (False, f"期望字符串类型")
        elif field_type == FieldType.INTEGER:
            return (True, None) if isinstance(value, int) and not isinstance(value, bool) else (False, f"期望整数类型")
        elif field_type == FieldType.DECIMAL:
            return (True, None) if isinstance(value, (int, float)) else (False, f"期望数值类型")
        elif field_type == FieldType.BOOLEAN:
            return (True, None) if isinstance(value, bool) else (False, f"期望布尔类型")
        elif field_type == FieldType.DATE:
            return (True, None) if isinstance(value, date) else (False, f"期望日期类型")
        elif field_type == FieldType.ENUM:
            if field_schema.domain and value not in field_schema.domain:
                return False, f"值 {value} 不在枚举值 {field_schema.domain} 中"
        return True, None