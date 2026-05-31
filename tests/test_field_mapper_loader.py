"""
测试字段映射 YAML 加载器
"""

import pytest
from datetime import date

from src.field_mapper.loader import (
    FieldMappingYAMLLoader,
    YAMLLoadError,
)
from src.field_mapper.models import DataType


class TestFieldMappingYAMLLoader:
    """测试 FieldMappingYAMLLoader"""

    @pytest.fixture
    def yaml_content(self):
        """YAML 内容"""
        return """
table_id: "TEST_TABLE"
table_name: "测试映射表"
version: "1.0"
effective_date: 2024-01-01
mappings:
  - his_field_name: "field_a"
    caliber_field_name: "standard_a"
    his_data_type: "string"
    caliber_data_type: "string"
  - his_field_name: "field_b"
    caliber_field_name: "standard_b"
    his_data_type: "decimal"
    caliber_data_type: "decimal"
    default_value: 0
"""

    def test_load_from_string(self, yaml_content):
        """测试从字符串加载"""
        loader = FieldMappingYAMLLoader()
        result = loader.load_mapping_from_string(yaml_content)
        assert result is not None
        assert "TEST_TABLE" in loader.list_table_ids()

    def test_load_from_string_invalid_yaml(self):
        """测试无效 YAML"""
        loader = FieldMappingYAMLLoader()
        with pytest.raises(YAMLLoadError):
            loader.load_mapping_from_string("invalid: yaml: content:")

    def test_load_from_string_empty(self):
        """测试空 YAML"""
        loader = FieldMappingYAMLLoader()
        with pytest.raises(YAMLLoadError):
            loader.load_mapping_from_string("")

    def test_get_active_mapping(self, yaml_content):
        """测试获取激活映射表"""
        loader = FieldMappingYAMLLoader()
        loader.load_mapping_from_string(yaml_content)
        table = loader.get_active_mapping("TEST_TABLE")
        assert table is not None
        assert table.table_id == "TEST_TABLE"

    def test_get_mapping_by_version(self, yaml_content):
        """测试按版本获取"""
        loader = FieldMappingYAMLLoader()
        loader.load_mapping_from_string(yaml_content)
        table = loader.get_mapping_by_version("TEST_TABLE", "1.0")
        assert table is not None
        assert table.version == "1.0"

    def test_list_table_ids(self, yaml_content):
        """测试列出表ID"""
        loader = FieldMappingYAMLLoader()
        loader.load_mapping_from_string(yaml_content)
        ids = loader.list_table_ids()
        assert "TEST_TABLE" in ids


class TestFieldMappingYAMLLoaderWithFile:
    """使用实际文件的测试"""

    def test_load_sample_mapping_file(self):
        """测试加载样例映射文件"""
        import os
        loader = FieldMappingYAMLLoader()
        sample_path = os.path.join(
            os.path.dirname(__file__),
            "..", "data", "sample_field_mapping.yaml"
        )
        if os.path.exists(sample_path):
            result = loader.load_mapping(sample_path)
            assert result is not None
            assert "HIS_SETTLEMENT" in loader.list_table_ids()

            table = loader.get_active_mapping("HIS_SETTLEMENT")
            assert table is not None
            assert len(table.field_mappings) == 6