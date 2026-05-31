"""数据库层 - Pydantic 数据模型

定义所有 API 请求/响应数据结构，确保类型安全与验证。
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator


class DataType(str, Enum):
    """数据类型枚举"""
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    DATE = "date"
    DATETIME = "datetime"
    BOOLEAN = "boolean"
    JSON = "json"


class DeviationType(str, Enum):
    """偏差类型枚举"""
    DOMAIN_VIOLATION = "domain_violation"
    FORMULA_MISMATCH = "formula_mismatch"
    MISSING_VALUE = "missing_value"
    CALIBER_VERSION_DIFF = "caliber_version_diff"
    MAPPING_MISSING = "mapping_missing"
    AMBIGUOUS = "ambiguous"


class SeverityLevel(str, Enum):
    """严重程度枚举"""
    LOW = "low"      # 0-3
    MEDIUM = "medium"  # 4-6
    HIGH = "high"    # 7-9
    CRITICAL = "critical"  # 10


# ============ HIS 结算数据输入模型 ============

class HisSettlementInput(BaseModel):
    """HIS 结算数据输入模型"""
    batch_id: str = Field(..., description="批次ID")
    patient_id: str = Field(..., description="患者ID")
    visit_id: str = Field(..., description="就诊ID")
    settlement_date: str = Field(..., description="结算日期")
    department: str = Field(..., description="科室")
    doctor: Optional[str] = Field(None, description="医生")
    total_amount: float = Field(..., description="总金额")
    self_pay_amount: float = Field(..., description="自付金额")
    insurance_payment: float = Field(..., description="医保支付金额")
    diagnosis_code: str = Field(..., description="诊断编码")
    diagnosis_name: str = Field(..., description="诊断名称")
    items: List[Dict[str, Any]] = Field(default_factory=list, description="明细项目")
    extra_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="额外数据")

    @field_validator('total_amount', 'self_pay_amount', 'insurance_payment')
    @classmethod
    def validate_amount(cls, v):
        if v < 0:
            raise ValueError('金额不能为负数')
        return v


# ============ 口径规则输入模型 ============

class CaliberFieldRule(BaseModel):
    """口径字段规则"""
    field_name: str = Field(..., description="字段名")
    data_type: DataType = Field(..., description="数据类型")
    domain: Optional[List[Any]] = Field(None, description="定义域")
    formula: Optional[str] = Field(None, description="计算公式")
    default_value: Optional[Any] = Field(None, description="默认值")
    description: Optional[str] = Field(None, description="字段描述")


class CaliberRuleInput(BaseModel):
    """口径规则输入模型"""
    version: str = Field(..., description="规则版本")
    effective_date: str = Field(..., description="生效日期")
    rule_level: str = Field(..., description="规则级别：field/record/aggregation/cross_table/version")
    fields: List[CaliberFieldRule] = Field(..., description="字段规则列表")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="元数据")


# ============ 比对请求模型 ============

class CompareRequest(BaseModel):
    """单笔比对请求"""
    his_data: HisSettlementInput = Field(..., description="HIS 结算数据")
    caliber_rules: CaliberRuleInput = Field(..., description="口径规则")
    field_mapping_version: Optional[str] = Field(None, description="字段映射版本")


class BatchCompareRequest(BaseModel):
    """批量比对请求"""
    his_data_list: List[HisSettlementInput] = Field(..., description="HIS 结算数据列表", max_length=1000)
    caliber_rules: CaliberRuleInput = Field(..., description="口径规则")
    field_mapping_version: Optional[str] = Field(None, description="字段映射版本")
    operator: str = Field(default="system", description="操作员")


# ============ 比对响应模型 ============

class DeviationItem(BaseModel):
    """偏差项"""
    field_name: str = Field(..., description="字段名")
    deviation_type: DeviationType = Field(..., description="偏差类型")
    expected_value: Optional[Any] = Field(None, description="期望值")
    actual_value: Optional[Any] = Field(None, description="实际值")
    severity: int = Field(..., ge=0, le=10, description="严重程度 0-10")
    suggestion: Optional[str] = Field(None, description="建议")


class CompareResponse(BaseModel):
    """单笔比对响应"""
    batch_id: str = Field(..., description="批次ID")
    success: bool = Field(..., description="是否成功")
    deviation_count: int = Field(default=0, description="偏差数量")
    deviations: List[DeviationItem] = Field(default_factory=list, description="偏差列表")
    comparison_time: str = Field(..., description="比对时间")
    message: Optional[str] = Field(None, description="消息")


class BatchCompareResponse(BaseModel):
    """批量比对响应"""
    total_count: int = Field(..., description="总数量")
    success_count: int = Field(..., description="成功数量")
    deviation_count: int = Field(..., description="有偏差数量")
    batch_ids: List[str] = Field(..., description="批次ID列表")
    comparison_time: str = Field(..., description="比对时间")


# ============ 偏差报告模型 ============

class DeviationReport(BaseModel):
    """偏差报告"""
    batch_id: str = Field(..., description="批次ID")
    timestamp: str = Field(..., description="生成时间")
    operator: str = Field(..., description="操作员")
    his_version: str = Field(..., description="HIS版本")
    caliber_version: str = Field(..., description="口径规则版本")
    summary: Dict[str, Any] = Field(..., description="汇总信息")
    deviation_count: int = Field(default=0, description="偏差总数")
    deviation_list: List[DeviationItem] = Field(default_factory=list, description="偏差明细列表")
    compliance_rate: Optional[float] = Field(None, description="合规率")


# ============ 映射表输入模型 ============

class FieldMappingInput(BaseModel):
    """字段映射输入模型"""
    his_field: str = Field(..., description="HIS字段名")
    standard_field: str = Field(..., description="标准口径字段名")
    data_type: DataType = Field(..., description="数据类型")
    transform_rule: Optional[str] = Field(None, description="转换规则")
    default_value: Optional[Any] = Field(None, description="默认值")


class MappingTableInput(BaseModel):
    """映射表输入模型"""
    table_name: str = Field(..., description="映射表名")
    version: str = Field(..., description="版本")
    effective_date: str = Field(..., description="生效日期")
    field_mappings: List[FieldMappingInput] = Field(..., description="字段映射列表")


# ============ 报告生成请求 ============

class ReportGenerateRequest(BaseModel):
    """报告生成请求"""
    batch_id: str = Field(..., description="批次ID")
    report_type: str = Field(..., description="报告类型：json/html/appeal")
    output_path: Optional[str] = Field(None, description="输出路径")


# ============ 口径规则管理模型 ============

class CaliberRuleUploadResponse(BaseModel):
    """口径规则上传响应"""
    success: bool = Field(..., description="是否成功")
    version: str = Field(..., description="版本")
    message: str = Field(..., description="消息")


class CaliberRuleListItem(BaseModel):
    """口径规则列表项"""
    version: str = Field(..., description="版本")
    effective_date: str = Field(..., description="生效日期")
    rule_count: int = Field(..., description="规则数量")
    created_at: str = Field(..., description="创建时间")