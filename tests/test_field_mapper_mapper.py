"""
测试字段映射执行器
"""

import json
import pytest
from datetime import date

from src.field_mapper.loader import FieldMappingYAMLLoader
from src.field_mapper.mapper import FieldMapper, MappingResult


class TestMappingResult:
    """测试 MappingResult"""

    def test_add_mapped(self):
        """测试添加映射字段"""
        result = MappingResult()
        result.add_mapped("patient_id", "P001")
        assert result.mapped_fields["patient_id"] == "P001"

    def test_add_unmapped(self):
        """测试添加未映射字段"""
        result = MappingResult()
        result.add_unmapped("extra_field")
        assert "extra_field" in result.unmapped_fields

    def test_add_error(self):
        """测试添加错误"""
        result = MappingResult()
        result.add_error("field_a", "conversion failed")
        assert len(result.errors) == 1

    def test_is_success(self):
        """测试成功判断"""
        result = MappingResult()
        assert result.is_success() is True

        result.add_error("field_a", "error")
        assert result.is_success() is False

    def test_to_dict(self):
        """测试转换为字典"""
        result = MappingResult()
        result.add_mapped("patient_id", "P001")
        result.add_unmapped("extra_field")
        result.add_error("field_a", "error")

        d = result.to_dict()
        assert d["success"] is False
        assert d["mapped_fields"] == {"patient_id": "P001"}
        assert d["unmapped_fields"] == ["extra_field"]
        assert len(d["errors"]) == 1


class TestFieldMapper:
    """测试 FieldMapper"""

    @pytest.fixture
    def mapper(self):
        """字段映射执行器"""
        yaml_content = """
table_id: "HIS_SETTLEMENT"
table_name: "HIS结算字段映射表"
version: "1.0"
effective_date: 2024-01-01
mappings:
  - his_field_name: "patient_no"
    caliber_field_name: "patient_id"
    his_data_type: "string"
    caliber_data_type: "string"
  - his_field_name: "total_fee"
    caliber_field_name: "settlement_amount"
    his_data_type: "decimal"
    caliber_data_type: "decimal"
    default_value: 0
  - his_field_name: "insurance_payment"
    caliber_field_name: "insured_payment"
    his_data_type: "decimal"
    caliber_data_type: "decimal"
    default_value: 0
"""
        loader = FieldMappingYAMLLoader()
        loader.load_mapping_from_string(yaml_content)
        return FieldMapper(loader)

    def test_map_record_basic(self, mapper):
        """测试基本映射"""
        his_record = {
            "patient_no": "P001",
            "total_fee": 1500.00,
            "insurance_payment": 1050.00
        }
        result = mapper.map_record("HIS_SETTLEMENT", his_record)

        assert result.is_success() is True
        assert result.mapped_fields["patient_id"] == "P001"
        assert result.mapped_fields["settlement_amount"] == 1500.00
        assert result.mapped_fields["insured_payment"] == 1050.00

    def test_map_record_with_unmapped(self, mapper):
        """测试包含未映射字段"""
        his_record = {
            "patient_no": "P001",
            "extra_field": "extra_value"
        }
        result = mapper.map_record("HIS_SETTLEMENT", his_record)

        assert result.is_success() is True
        assert "extra_field" in result.unmapped_fields

    def test_map_record_with_default_value(self, mapper):
        """测试默认值填充"""
        his_record = {
            "patient_no": "P001",
            "total_fee": None  # Missing, should use default
        }
        result = mapper.map_record("HIS_SETTLEMENT", his_record)

        assert result.is_success() is True
        assert result.mapped_fields["settlement_amount"] == 0

    def test_map_batch(self, mapper):
        """测试批量映射"""
        his_records = [
            {"patient_no": "P001", "total_fee": 1500.00},
            {"patient_no": "P002", "total_fee": 2000.00}
        ]
        results = mapper.map_batch("HIS_SETTLEMENT", his_records)

        assert len(results) == 2
        assert results[0].mapped_fields["patient_id"] == "P001"
        assert results[1].mapped_fields["patient_id"] == "P002"


class TestFieldMapperWithFile:
    """使用实际文件的测试"""

    def test_map_sample_data(self):
        """测试样例数据映射"""
        import os

        # Load mapping
        loader = FieldMappingYAMLLoader()
        sample_mapping_path = os.path.join(
            os.path.dirname(__file__),
            "..", "data", "sample_field_mapping.yaml"
        )
        sample_data_path = os.path.join(
            os.path.dirname(__file__),
            "..", "data", "sample_his_settlement.json"
        )

        if os.path.exists(sample_mapping_path) and os.path.exists(sample_data_path):
            loader.load_mapping(sample_mapping_path)
            mapper = FieldMapper(loader)

            # Load HIS data
            with open(sample_data_path, "r", encoding="utf-8") as f:
                his_records = json.load(f)

            # Map first record
            result = mapper.map_record("HIS_SETTLEMENT", his_records[0])

            # Debug output if failed
            if not result.is_success():
                print(f"Errors: {result.errors}")
                print(f"Unmapped: {result.unmapped_fields}")

            assert result.is_success() is True
            assert "patient_id" in result.mapped_fields
            assert "settlement_amount" in result.mapped_fields
            assert result.mapped_fields["settlement_amount"] == 1580.50