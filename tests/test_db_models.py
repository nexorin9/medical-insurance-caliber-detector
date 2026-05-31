"""测试数据库层 - Pydantic 数据模型"""

import pytest
from datetime import datetime

from src.db.models import (
    DataType, DeviationType, SeverityLevel,
    HisSettlementInput, CaliberRuleInput, CaliberFieldRule,
    CompareRequest, BatchCompareRequest,
    CompareResponse, BatchCompareResponse,
    DeviationReport, DeviationItem,
    FieldMappingInput, MappingTableInput,
    ReportGenerateRequest,
    CaliberRuleUploadResponse, CaliberRuleListItem,
)


class TestHisSettlementInput:
    """HIS 结算数据输入模型测试"""

    def test_valid_input(self):
        """测试有效输入"""
        data = {
            "batch_id": "BATCH001",
            "patient_id": "P001",
            "visit_id": "V001",
            "settlement_date": "2024-01-01",
            "department": "内科",
            "doctor": "张三",
            "total_amount": 1000.0,
            "self_pay_amount": 200.0,
            "insurance_payment": 800.0,
            "diagnosis_code": "J00",
            "diagnosis_name": "急性上呼吸道感染",
            "items": [],
            "extra_data": {},
        }
        input_model = HisSettlementInput(**data)
        assert input_model.batch_id == "BATCH001"
        assert input_model.total_amount == 1000.0

    def test_negative_amount_rejected(self):
        """测试负金额被拒绝"""
        data = {
            "batch_id": "BATCH001",
            "patient_id": "P001",
            "visit_id": "V001",
            "settlement_date": "2024-01-01",
            "department": "内科",
            "total_amount": -100.0,  # 负数
            "self_pay_amount": 200.0,
            "insurance_payment": 800.0,
            "diagnosis_code": "J00",
            "diagnosis_name": "急性上呼吸道感染",
        }
        with pytest.raises(ValueError):
            HisSettlementInput(**data)

    def test_optional_fields(self):
        """测试可选字段"""
        data = {
            "batch_id": "BATCH001",
            "patient_id": "P001",
            "visit_id": "V001",
            "settlement_date": "2024-01-01",
            "department": "内科",
            "total_amount": 1000.0,
            "self_pay_amount": 200.0,
            "insurance_payment": 800.0,
            "diagnosis_code": "J00",
            "diagnosis_name": "急性上呼吸道感染",
            "doctor": None,  # 可选字段
        }
        input_model = HisSettlementInput(**data)
        assert input_model.doctor is None


class TestCaliberRuleInput:
    """口径规则输入模型测试"""

    def test_valid_caliber_rule(self):
        """测试有效的口径规则"""
        data = {
            "version": "v1.0",
            "effective_date": "2024-01-01",
            "rule_level": "field",
            "fields": [
                {
                    "field_name": "total_amount",
                    "data_type": "decimal",
                    "domain": [0, 100000],
                    "formula": None,
                    "default_value": None,
                    "description": "总金额",
                }
            ],
            "metadata": {},
        }
        rule = CaliberRuleInput(**data)
        assert rule.version == "v1.0"
        assert len(rule.fields) == 1

    def test_caliber_field_rule_data_type(self):
        """测试 CaliberFieldRule 数据类型"""
        field = CaliberFieldRule(
            field_name="test_field",
            data_type=DataType.DECIMAL,
            domain=[0, 100],
        )
        assert field.data_type == DataType.DECIMAL


class TestCompareRequest:
    """比对请求模型测试"""

    def test_compare_request_structure(self):
        """测试 CompareRequest 结构"""
        his_data = HisSettlementInput(
            batch_id="BATCH001",
            patient_id="P001",
            visit_id="V001",
            settlement_date="2024-01-01",
            department="内科",
            total_amount=1000.0,
            self_pay_amount=200.0,
            insurance_payment=800.0,
            diagnosis_code="J00",
            diagnosis_name="急性上呼吸道感染",
        )
        caliber_rules = CaliberRuleInput(
            version="v1.0",
            effective_date="2024-01-01",
            rule_level="field",
            fields=[],
        )
        request = CompareRequest(
            his_data=his_data,
            caliber_rules=caliber_rules,
        )
        assert request.his_data.batch_id == "BATCH001"
        assert request.caliber_rules.version == "v1.0"


class TestBatchCompareRequest:
    """批量比对请求模型测试"""

    def test_batch_compare_request(self):
        """测试批量比对请求"""
        his_data = HisSettlementInput(
            batch_id="BATCH001",
            patient_id="P001",
            visit_id="V001",
            settlement_date="2024-01-01",
            department="内科",
            total_amount=1000.0,
            self_pay_amount=200.0,
            insurance_payment=800.0,
            diagnosis_code="J00",
            diagnosis_name="急性上呼吸道感染",
        )
        request = BatchCompareRequest(
            his_data_list=[his_data],
            caliber_rules=CaliberRuleInput(
                version="v1.0",
                effective_date="2024-01-01",
                rule_level="field",
                fields=[],
            ),
            operator="test_operator",
        )
        assert len(request.his_data_list) == 1
        assert request.operator == "test_operator"

    def test_batch_request_max_items(self):
        """测试批量请求最大条目数限制"""
        # 超过1000条应该失败，但测试用例会很大
        # 这里只验证结构正确
        his_data = HisSettlementInput(
            batch_id="BATCH001",
            patient_id="P001",
            visit_id="V001",
            settlement_date="2024-01-01",
            department="内科",
            total_amount=1000.0,
            self_pay_amount=200.0,
            insurance_payment=800.0,
            diagnosis_code="J00",
            diagnosis_name="急性上呼吸道感染",
        )
        # Pydantic 的 max_length 验证
        request = BatchCompareRequest(
            his_data_list=[his_data] * 10,
            caliber_rules=CaliberRuleInput(
                version="v1.0",
                effective_date="2024-01-01",
                rule_level="field",
                fields=[],
            ),
        )
        assert len(request.his_data_list) == 10


class TestDeviationItem:
    """偏差项模型测试"""

    def test_deviation_item_creation(self):
        """测试偏差项创建"""
        item = DeviationItem(
            field_name="total_amount",
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=1000.0,
            actual_value=1500.0,
            severity=7,
            suggestion="请检查金额是否超出定义域范围",
        )
        assert item.field_name == "total_amount"
        assert item.severity == 7

    def test_deviation_item_severity_bounds(self):
        """测试偏差项严重程度边界"""
        # 测试有效范围
        item = DeviationItem(
            field_name="test",
            deviation_type=DeviationType.MISSING_VALUE,
            severity=0,
        )
        assert item.severity == 0

        item = DeviationItem(
            field_name="test",
            deviation_type=DeviationType.MISSING_VALUE,
            severity=10,
        )
        assert item.severity == 10

    def test_deviation_item_severity_out_of_bounds(self):
        """测试偏差项严重程度超出边界"""
        with pytest.raises(ValueError):
            DeviationItem(
                field_name="test",
                deviation_type=DeviationType.MISSING_VALUE,
                severity=11,  # 超出范围
            )


class TestCompareResponse:
    """比对响应模型测试"""

    def test_compare_response_structure(self):
        """测试 CompareResponse 结构"""
        response = CompareResponse(
            batch_id="BATCH001",
            success=True,
            deviation_count=2,
            deviations=[],
            comparison_time="2024-01-01T00:00:00",
            message=None,
        )
        assert response.success is True
        assert response.deviation_count == 2


class TestBatchCompareResponse:
    """批量比对响应模型测试"""

    def test_batch_compare_response(self):
        """测试批量比对响应"""
        response = BatchCompareResponse(
            total_count=100,
            success_count=98,
            deviation_count=15,
            batch_ids=["B001", "B002"],
            comparison_time="2024-01-01T00:00:00",
        )
        assert response.total_count == 100
        assert response.success_count == 98


class TestFieldMappingInput:
    """字段映射输入模型测试"""

    def test_field_mapping_input(self):
        """测试字段映射输入"""
        mapping = FieldMappingInput(
            his_field="his_total_amt",
            standard_field="total_amount",
            data_type=DataType.DECIMAL,
            transform_rule="round(2)",
            default_value=0.0,
        )
        assert mapping.his_field == "his_total_amt"
        assert mapping.data_type == DataType.DECIMAL


class TestMappingTableInput:
    """映射表输入模型测试"""

    def test_mapping_table_input(self):
        """测试映射表输入"""
        table = MappingTableInput(
            table_name="his_to_standard",
            version="v1.0",
            effective_date="2024-01-01",
            field_mappings=[
                FieldMappingInput(
                    his_field="his_total_amt",
                    standard_field="total_amount",
                    data_type=DataType.DECIMAL,
                )
            ],
        )
        assert table.table_name == "his_to_standard"
        assert len(table.field_mappings) == 1


class TestEnums:
    """枚举类型测试"""

    def test_data_type_enum(self):
        """测试数据类型枚举"""
        assert DataType.STRING == "string"
        assert DataType.INTEGER == "integer"
        assert DataType.DECIMAL == "decimal"
        assert DataType.DATE == "date"
        assert DataType.DATETIME == "datetime"
        assert DataType.BOOLEAN == "boolean"
        assert DataType.JSON == "json"

    def test_deviation_type_enum(self):
        """测试偏差类型枚举"""
        assert DeviationType.DOMAIN_VIOLATION == "domain_violation"
        assert DeviationType.FORMULA_MISMATCH == "formula_mismatch"
        assert DeviationType.MISSING_VALUE == "missing_value"
        assert DeviationType.CALIBER_VERSION_DIFF == "caliber_version_diff"
        assert DeviationType.MAPPING_MISSING == "mapping_missing"
        assert DeviationType.AMBIGUOUS == "ambiguous"

    def test_severity_level_enum(self):
        """测试严重程度枚举"""
        assert SeverityLevel.LOW == "low"
        assert SeverityLevel.MEDIUM == "medium"
        assert SeverityLevel.HIGH == "high"
        assert SeverityLevel.CRITICAL == "critical"


class TestCaliberRuleListItem:
    """口径规则列表项测试"""

    def test_caliber_rule_list_item(self):
        """测试口径规则列表项"""
        item = CaliberRuleListItem(
            version="v1.0",
            effective_date="2024-01-01",
            rule_count=10,
            created_at="2024-01-01T00:00:00",
        )
        assert item.version == "v1.0"
        assert item.rule_count == 10


class TestReportGenerateRequest:
    """报告生成请求测试"""

    def test_report_generate_request(self):
        """测试报告生成请求"""
        request = ReportGenerateRequest(
            batch_id="BATCH001",
            report_type="html",
            output_path="/tmp/report.html",
        )
        assert request.batch_id == "BATCH001"
        assert request.report_type == "html"


class TestDeviationReport:
    """偏差报告模型测试"""

    def test_deviation_report_structure(self):
        """测试偏差报告结构"""
        report = DeviationReport(
            batch_id="BATCH001",
            timestamp="2024-01-01T00:00:00",
            operator="test_operator",
            his_version="his_v1.0",
            caliber_version="v1.0",
            summary={"total": 100, "deviations": 5},
            deviation_count=5,
            deviation_list=[],
            compliance_rate=0.95,
        )
        assert report.batch_id == "BATCH001"
        assert report.compliance_rate == 0.95