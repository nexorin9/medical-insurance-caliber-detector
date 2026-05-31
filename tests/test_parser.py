"""
测试口径规则解析器
"""

import json
from datetime import date

import pytest

from src.caliber_parser.parser import (
    CaliberParser,
    CaliberParseError,
    RuleConflictError,
)
from src.caliber_parser.schema import RuleLevel


class TestCaliberParser:
    """测试 CaliberParser"""

    @pytest.fixture
    def sample_data(self):
        """样例规则数据"""
        return {
            "document_id": "TEST_DOC_001",
            "document_name": "测试文档",
            "publisher": "测试机构",
            "publish_date": "2024-01-01",
            "rules": [
                {
                    "rule_id": "R001",
                    "rule_level": "field",
                    "rule_name": "字段规则",
                    "version": "1.0",
                    "effective_date": "2024-01-01",
                    "field_schemas": [
                        {
                            "field_name": "patient_id",
                            "field_type": "string"
                        },
                        {
                            "field_name": "amount",
                            "field_type": "decimal",
                            "domain_min": 0
                        }
                    ]
                },
                {
                    "rule_id": "R002",
                    "rule_level": "record",
                    "rule_name": "记录规则",
                    "version": "1.0",
                    "effective_date": "2024-01-01",
                    "record_constraints": ["patient_id is not null"]
                }
            ]
        }

    @pytest.fixture
    def parser(self):
        """解析器实例"""
        return CaliberParser()

    def test_load_rules_from_dict(self, parser, sample_data):
        """测试从字典加载规则"""
        doc = parser.load_rules_from_dict(sample_data)
        assert doc.document_id == "TEST_DOC_001"
        assert parser.get_rule_count() == 2

    def test_get_field_rules(self, parser, sample_data):
        """测试获取字段规则"""
        parser.load_rules_from_dict(sample_data)
        rules = parser.get_field_rules("patient_id")
        assert len(rules) == 1
        assert rules[0].rule_id == "R001"

        rules = parser.get_field_rules("amount")
        assert len(rules) == 1

    def test_get_field_rules_with_version(self, parser, sample_data):
        """测试按版本过滤获取字段规则"""
        parser.load_rules_from_dict(sample_data)
        rules = parser.get_field_rules("patient_id", version="1.0")
        assert len(rules) == 1

        rules = parser.get_field_rules("patient_id", version="2.0")
        assert len(rules) == 0

    def test_get_aggregation_rules(self, parser, sample_data):
        """测试获取聚合级规则"""
        # Add aggregation rule
        sample_data["rules"].append({
            "rule_id": "R003",
            "rule_level": "aggregation",
            "rule_name": "聚合规则",
            "version": "1.0",
            "effective_date": "2024-01-01",
            "aggregation_rules": {"total": "SUM(amount)"}
        })
        parser.load_rules_from_dict(sample_data)
        rules = parser.get_aggregation_rules()
        assert len(rules) == 1
        assert rules[0].rule_id == "R003"

    def test_get_all_versions(self, parser, sample_data):
        """测试获取所有版本"""
        parser.load_rules_from_dict(sample_data)
        versions = parser.get_all_versions()
        assert "1.0" in versions

    def test_get_rules_by_version(self, parser, sample_data):
        """测试获取指定版本规则"""
        parser.load_rules_from_dict(sample_data)
        rules = parser.get_rules_by_version("1.0")
        assert len(rules) == 2

        rules = parser.get_rules_by_version("2.0")
        assert len(rules) == 0

    def test_detect_conflicts_no_conflict(self, parser, sample_data):
        """测试无冲突时检测"""
        parser.load_rules_from_dict(sample_data)
        conflicts = parser.detect_conflicts()
        assert len(conflicts) == 0

    def test_detect_conflicts_with_conflict(self, parser, sample_data):
        """测试有冲突时检测"""
        # Add a rule with same field but different version
        sample_data["rules"].append({
            "rule_id": "R004",
            "rule_level": "field",
            "rule_name": "字段规则v2",
            "version": "2.0",
            "effective_date": "2024-06-01",
            "field_schemas": [
                {
                    "field_name": "patient_id",
                    "field_type": "string"
                }
            ]
        })
        parser.load_rules_from_dict(sample_data)
        conflicts = parser.detect_conflicts()
        assert len(conflicts) == 1
        field_name, rules = conflicts[0]
        assert field_name == "patient_id"
        assert len(rules) == 2

    def test_get_active_rules(self, parser, sample_data):
        """测试获取有效规则"""
        # Add an expired rule
        sample_data["rules"].append({
            "rule_id": "R005",
            "rule_level": "field",
            "rule_name": "过期规则",
            "version": "0.9",
            "effective_date": "2024-01-01",
            "expiration_date": "2024-05-31",
            "field_schemas": [
                {
                    "field_name": "old_field",
                    "field_type": "string"
                }
            ]
        })
        parser.load_rules_from_dict(sample_data)

        # On 2024-06-01, only active rules should be returned
        active = parser.get_active_rules(date(2024, 6, 1))
        rule_ids = [r.rule_id for r in active]
        assert "R001" in rule_ids
        assert "R002" in rule_ids
        assert "R005" not in rule_ids

    def test_load_rules_file_not_found(self, parser):
        """测试文件不存在"""
        with pytest.raises(CaliberParseError):
            parser.load_rules("nonexistent.json")

    def test_get_document(self, parser, sample_data):
        """测试获取规则文档"""
        parser.load_rules_from_dict(sample_data)
        doc = parser.get_document()
        assert doc is not None
        assert doc.document_name == "测试文档"


class TestCaliberParserWithFile:
    """使用实际文件测试解析器"""

    def test_load_sample_caliber_rules(self):
        """测试加载样例口径规则文件"""
        import os
        parser = CaliberParser()
        sample_path = os.path.join(
            os.path.dirname(__file__),
            "..", "data", "sample_caliber_rules.json"
        )
        if os.path.exists(sample_path):
            doc = parser.load_rules(sample_path)
            assert doc.document_id == "MEDICAL_INSurance_2024_V1"
            assert len(doc.rules) == 6