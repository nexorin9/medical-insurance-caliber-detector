"""
测试口径规则 JSON Schema
"""

from datetime import date

import pytest
from pydantic import ValidationError

from src.caliber_parser.schema import (
    CaliberFieldSchema,
    CaliberRuleSchema,
    CaliberRulesDocument,
    CaliberFieldValidator,
    FieldType,
    RuleLevel,
)


class TestCaliberFieldSchema:
    """测试字段 Schema"""

    def test_valid_field_schema(self):
        """测试有效字段 Schema"""
        field = CaliberFieldSchema(
            field_name="patient_id",
            field_type=FieldType.STRING,
            domain=["P001", "P002", "P003"],
            description="患者ID"
        )
        assert field.field_name == "patient_id"
        assert field.field_type == FieldType.STRING

    def test_empty_field_name_rejected(self):
        """测试空字段名被拒绝"""
        with pytest.raises(ValidationError):
            CaliberFieldSchema(
                field_name="",
                field_type=FieldType.STRING
            )

    def test_field_name_whitespace_rejected(self):
        """测试空白字段名被拒绝"""
        with pytest.raises(ValidationError):
            CaliberFieldSchema(
                field_name="   ",
                field_type=FieldType.STRING
            )

    def test_domain_with_range_conflict(self):
        """测试定义域不能同时指定 domain 和 range"""
        with pytest.raises(ValidationError):
            CaliberFieldSchema(
                field_name="amount",
                field_type=FieldType.DECIMAL,
                domain=[1, 2, 3],
                domain_min=0,
                domain_max=100
            )

    def test_domain_validation(self):
        """测试定义域验证"""
        field = CaliberFieldSchema(
            field_name="status",
            field_type=FieldType.ENUM,
            domain=["active", "inactive"]
        )
        valid, msg = CaliberFieldValidator.validate_domain(field, "active")
        assert valid is True
        assert msg is None

        valid, msg = CaliberFieldValidator.validate_domain(field, "unknown")
        assert valid is False

    def test_numeric_range_validation(self):
        """测试数值范围验证"""
        field = CaliberFieldSchema(
            field_name="amount",
            field_type=FieldType.DECIMAL,
            domain_min=0,
            domain_max=1000
        )
        valid, msg = CaliberFieldValidator.validate_domain(field, 500)
        assert valid is True

        valid, msg = CaliberFieldValidator.validate_domain(field, -1)
        assert valid is False

        valid, msg = CaliberFieldValidator.validate_domain(field, 1001)
        assert valid is False

    def test_type_validation(self):
        """测试类型验证"""
        field = CaliberFieldSchema(
            field_name="count",
            field_type=FieldType.INTEGER
        )
        valid, msg = CaliberFieldValidator.validate_type(field, 10)
        assert valid is True

        valid, msg = CaliberFieldValidator.validate_type(field, "10")
        assert valid is False


class TestCaliberRuleSchema:
    """测试规则 Schema"""

    def test_valid_field_level_rule(self):
        """测试有效字段级规则"""
        rule = CaliberRuleSchema(
            rule_id="R001",
            rule_level=RuleLevel.FIELD,
            rule_name="患者ID规则",
            version="1.0",
            effective_date=date(2024, 1, 1),
            field_schemas=[
                CaliberFieldSchema(
                    field_name="patient_id",
                    field_type=FieldType.STRING
                )
            ]
        )
        assert rule.rule_id == "R001"
        assert rule.rule_level == RuleLevel.FIELD

    def test_field_level_requires_field_schemas(self):
        """测试字段级规则需要 field_schemas"""
        with pytest.raises(ValidationError):
            CaliberRuleSchema(
                rule_id="R001",
                rule_level=RuleLevel.FIELD,
                rule_name="患者ID规则",
                version="1.0",
                effective_date=date(2024, 1, 1)
            )

    def test_record_level_requires_constraints(self):
        """测试记录级规则需要 record_constraints"""
        with pytest.raises(ValidationError):
            CaliberRuleSchema(
                rule_id="R002",
                rule_level=RuleLevel.RECORD,
                rule_name="记录约束规则",
                version="1.0",
                effective_date=date(2024, 1, 1)
            )

    def test_aggregation_level_requires_rules(self):
        """测试聚合级规则需要 aggregation_rules"""
        with pytest.raises(ValidationError):
            CaliberRuleSchema(
                rule_id="R003",
                rule_level=RuleLevel.AGGREGATION,
                rule_name="聚合规则",
                version="1.0",
                effective_date=date(2024, 1, 1)
            )

    def test_cross_table_level_requires_rules(self):
        """测试跨表级规则需要 cross_table_rules"""
        with pytest.raises(ValidationError):
            CaliberRuleSchema(
                rule_id="R004",
                rule_level=RuleLevel.CROSS_TABLE,
                rule_name="跨表规则",
                version="1.0",
                effective_date=date(2024, 1, 1)
            )

    def test_version_level_requires_changes(self):
        """测试版本级规则需要 version_changes"""
        with pytest.raises(ValidationError):
            CaliberRuleSchema(
                rule_id="R005",
                rule_level=RuleLevel.VERSION,
                rule_name="版本规则",
                version="1.0",
                effective_date=date(2024, 1, 1)
            )

    def test_expiration_date_validation(self):
        """测试失效日期不能早于生效日期"""
        with pytest.raises(ValidationError):
            CaliberRuleSchema(
                rule_id="R006",
                rule_level=RuleLevel.FIELD,
                rule_name="测试规则",
                version="1.0",
                effective_date=date(2024, 6, 1),
                expiration_date=date(2024, 1, 1),
                field_schemas=[]
            )


class TestCaliberRulesDocument:
    """测试规则文档"""

    def test_get_rules_by_level(self):
        """测试按级别筛选规则"""
        doc = CaliberRulesDocument(
            document_id="D001",
            document_name="医保目录",
            publisher="国家医保局",
            publish_date=date(2024, 1, 1),
            rules=[
                CaliberRuleSchema(
                    rule_id="R001",
                    rule_level=RuleLevel.FIELD,
                    rule_name="字段规则",
                    version="1.0",
                    effective_date=date(2024, 1, 1),
                    field_schemas=[
                        CaliberFieldSchema(
                            field_name="patient_id",
                            field_type=FieldType.STRING
                        )
                    ]
                ),
                CaliberRuleSchema(
                    rule_id="R002",
                    rule_level=RuleLevel.RECORD,
                    rule_name="记录规则",
                    version="1.0",
                    effective_date=date(2024, 1, 1),
                    record_constraints=["patient_id is not null"]
                )
            ]
        )
        field_rules = doc.get_rules_by_level(RuleLevel.FIELD)
        assert len(field_rules) == 1
        assert field_rules[0].rule_id == "R001"

    def test_get_active_rules(self):
        """测试获取有效规则"""
        doc = CaliberRulesDocument(
            document_id="D001",
            document_name="医保目录",
            publisher="国家医保局",
            publish_date=date(2024, 1, 1),
            rules=[
                CaliberRuleSchema(
                    rule_id="R001",
                    rule_level=RuleLevel.FIELD,
                    rule_name="有效规则",
                    version="1.0",
                    effective_date=date(2024, 1, 1),
                    expiration_date=date(2024, 12, 31),
                    field_schemas=[
                        CaliberFieldSchema(
                            field_name="patient_id",
                            field_type=FieldType.STRING
                        )
                    ]
                ),
                CaliberRuleSchema(
                    rule_id="R002",
                    rule_level=RuleLevel.FIELD,
                    rule_name="过期规则",
                    version="1.0",
                    effective_date=date(2024, 1, 1),
                    expiration_date=date(2024, 6, 1),
                    field_schemas=[
                        CaliberFieldSchema(
                            field_name="visit_id",
                            field_type=FieldType.STRING
                        )
                    ]
                )
            ]
        )
        active = doc.get_active_rules(date(2024, 6, 2))
        assert len(active) == 1
        assert active[0].rule_id == "R001"