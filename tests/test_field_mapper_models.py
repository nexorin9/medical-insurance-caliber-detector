"""
测试字段映射配置模型
"""

from datetime import date

import pytest
from pydantic import ValidationError

from src.field_mapper.models import (
    DataType,
    FieldMappingConfig,
    MappingTableConfig,
    FieldMappingLoader,
)


class TestFieldMappingConfig:
    """测试字段映射配置"""

    def test_valid_mapping_config(self):
        """测试有效映射配置"""
        config = FieldMappingConfig(
            his_field_name="patient_no",
            caliber_field_name="patient_id",
            his_data_type=DataType.STRING,
            caliber_data_type=DataType.STRING
        )
        assert config.his_field_name == "patient_no"
        assert config.caliber_field_name == "patient_id"

    def test_empty_his_field_rejected(self):
        """测试空 HIS 字段名被拒绝"""
        with pytest.raises(ValidationError):
            FieldMappingConfig(
                his_field_name="",
                caliber_field_name="patient_id",
                his_data_type=DataType.STRING,
                caliber_data_type=DataType.STRING
            )

    def test_default_value_optional(self):
        """测试默认值可选"""
        config = FieldMappingConfig(
            his_field_name="patient_no",
            caliber_field_name="patient_id",
            his_data_type=DataType.STRING,
            caliber_data_type=DataType.STRING,
            default_value=None
        )
        assert config.default_value is None


class TestMappingTableConfig:
    """测试映射表配置"""

    def test_valid_table_config(self):
        """测试有效映射表配置"""
        table = MappingTableConfig(
            table_id="HIS_SETTLEMENT",
            table_name="HIS结算映射表",
            version="1.0",
            effective_date=date(2024, 1, 1),
            field_mappings=[
                FieldMappingConfig(
                    his_field_name="patient_no",
                    caliber_field_name="patient_id",
                    his_data_type=DataType.STRING,
                    caliber_data_type=DataType.STRING
                )
            ]
        )
        assert table.table_id == "HIS_SETTLEMENT"
        assert len(table.field_mappings) == 1

    def test_expiration_date_validation(self):
        """测试失效日期验证"""
        with pytest.raises(ValidationError):
            MappingTableConfig(
                table_id="HIS_SETTLEMENT",
                table_name="HIS结算映射表",
                version="1.0",
                effective_date=date(2024, 6, 1),
                expiration_date=date(2024, 1, 1),
                field_mappings=[
                    FieldMappingConfig(
                        his_field_name="patient_no",
                        caliber_field_name="patient_id",
                        his_data_type=DataType.STRING,
                        caliber_data_type=DataType.STRING
                    )
                ]
            )

    def test_mappings_required(self):
        """测试映射列表必须非空"""
        with pytest.raises(ValidationError):
            MappingTableConfig(
                table_id="HIS_SETTLEMENT",
                table_name="HIS结算映射表",
                version="1.0",
                effective_date=date(2024, 1, 1),
                field_mappings=[]
            )


class TestFieldMappingLoader:
    """测试字段映射加载器"""

    @pytest.fixture
    def sample_table(self):
        """样例映射表"""
        return MappingTableConfig(
            table_id="HIS_SETTLEMENT",
            table_name="HIS结算映射表",
            version="1.0",
            effective_date=date(2024, 1, 1),
            field_mappings=[
                FieldMappingConfig(
                    his_field_name="patient_no",
                    caliber_field_name="patient_id",
                    his_data_type=DataType.STRING,
                    caliber_data_type=DataType.STRING
                ),
                FieldMappingConfig(
                    his_field_name="total_fee",
                    caliber_field_name="settlement_amount",
                    his_data_type=DataType.DECIMAL,
                    caliber_data_type=DataType.DECIMAL,
                    default_value=0
                )
            ]
        )

    def test_load_mapping_table(self, sample_table):
        """测试加载映射表"""
        loader = FieldMappingLoader()
        loader.load_mapping_table(sample_table)
        table = loader.get_active_mapping("HIS_SETTLEMENT")
        assert table is not None
        assert table.table_id == "HIS_SETTLEMENT"

    def test_get_field_mapping(self, sample_table):
        """测试获取字段映射"""
        loader = FieldMappingLoader()
        loader.load_mapping_table(sample_table)
        mapping = loader.get_field_mapping("HIS_SETTLEMENT", "patient_no")
        assert mapping is not None
        assert mapping.caliber_field_name == "patient_id"

    def test_get_field_mapping_not_found(self, sample_table):
        """测试字段映射未找到"""
        loader = FieldMappingLoader()
        loader.load_mapping_table(sample_table)
        mapping = loader.get_field_mapping("HIS_SETTLEMENT", "nonexistent")
        assert mapping is None

    def test_get_mapping_by_version(self, sample_table):
        """测试按版本获取映射"""
        loader = FieldMappingLoader()
        loader.load_mapping_table(sample_table)
        table = loader.get_mapping_by_version("HIS_SETTLEMENT", "1.0")
        assert table is not None
        assert table.version == "1.0"

    def test_list_table_ids(self, sample_table):
        """测试列出映射表ID"""
        loader = FieldMappingLoader()
        loader.load_mapping_table(sample_table)
        ids = loader.list_table_ids()
        assert "HIS_SETTLEMENT" in ids

    def test_version_indexing(self):
        """测试版本索引"""
        table_v1 = MappingTableConfig(
            table_id="HIS_SETTLEMENT",
            table_name="HIS结算映射表",
            version="1.0",
            effective_date=date(2024, 1, 1),
            field_mappings=[
                FieldMappingConfig(
                    his_field_name="patient_no",
                    caliber_field_name="patient_id",
                    his_data_type=DataType.STRING,
                    caliber_data_type=DataType.STRING
                )
            ]
        )
        table_v2 = MappingTableConfig(
            table_id="HIS_SETTLEMENT",
            table_name="HIS结算映射表v2",
            version="2.0",
            effective_date=date(2024, 6, 1),
            field_mappings=[
                FieldMappingConfig(
                    his_field_name="patient_no",
                    caliber_field_name="patient_id",
                    his_data_type=DataType.STRING,
                    caliber_data_type=DataType.STRING
                ),
                FieldMappingConfig(
                    his_field_name="old_field",
                    caliber_field_name="new_field",
                    his_data_type=DataType.STRING,
                    caliber_data_type=DataType.STRING
                )
            ]
        )

        loader = FieldMappingLoader()
        loader.load_mapping_table(table_v1)
        loader.load_mapping_table(table_v2)

        # v1
        table1 = loader.get_mapping_by_version("HIS_SETTLEMENT", "1.0")
        assert table1 is not None
        assert table1.version == "1.0"

        # v2
        table2 = loader.get_mapping_by_version("HIS_SETTLEMENT", "2.0")
        assert table2 is not None
        assert table2.version == "2.0"

        # active should be v2 (later effective date)
        active = loader.get_active_mapping("HIS_SETTLEMENT")
        assert active.version == "2.0"