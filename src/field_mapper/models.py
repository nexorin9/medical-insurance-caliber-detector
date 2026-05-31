"""
字段映射引擎配置模型
HIS 私有字段到标准口径字段的映射配置
"""

from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class DataType(str, Enum):
    """数据类型"""
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    DATE = "date"
    DATETIME = "datetime"
    BOOLEAN = "boolean"


class FieldMappingConfig(BaseModel):
    """字段映射配置"""
    his_field_name: str = Field(..., description="HIS 私有字段名", min_length=1)
    caliber_field_name: str = Field(..., description="标准口径字段名", min_length=1)
    his_data_type: DataType = Field(..., description="HIS 数据类型")
    caliber_data_type: DataType = Field(..., description="标准口径数据类型")
    transform_rule: Optional[str] = Field(default=None, description="转换规则表达式")
    default_value: Optional[Any] = Field(default=None, description="默认值（当 HIS 字段缺失时）")
    description: Optional[str] = Field(default=None, description="映射说明")


class MappingTableConfig(BaseModel):
    """映射表配置"""
    table_id: str = Field(..., description="映射表ID", min_length=1)
    table_name: str = Field(..., description="映射表名称")
    version: str = Field(..., description="映射表版本", min_length=1)
    effective_date: date = Field(..., description="生效日期")
    expiration_date: Optional[date] = Field(default=None, description="失效日期")
    field_mappings: list[FieldMappingConfig] = Field(..., description="字段映射列表", min_length=1)
    active: bool = Field(default=False, description="是否激活")
    path: Optional[str] = Field(default=None, description="映射表文件路径")
    description: Optional[str] = Field(default=None, description="映射表说明")

    @field_validator("expiration_date")
    @classmethod
    def validate_expiration_date(cls, v: Optional[date], info) -> Optional[date]:
        effective_date = info.data.get("effective_date")
        if v is not None and effective_date is not None and v < effective_date:
            raise ValueError("失效日期不能早于生效日期")
        return v


class FieldMappingLoader:
    """字段映射加载器"""

    def __init__(self):
        self._tables: dict[str, MappingTableConfig] = {}
        self._version_index: dict[str, MappingTableConfig] = {}
        self._field_index: dict[str, dict[str, FieldMappingConfig]] = {}
        self._active_version: dict[str, str] = {}  # table_id -> version

    def load_mapping_table(self, table: MappingTableConfig) -> None:
        """加载映射表"""
        table_id = table.table_id
        version = table.version

        # Store by table_id (latest version)
        if table_id not in self._tables or \
           self._tables[table_id].effective_date <= table.effective_date:
            self._tables[table_id] = table

        # Store by version
        key = f"{table_id}:{version}"
        self._version_index[key] = table

        # Build field index
        if table_id not in self._field_index:
            self._field_index[table_id] = {}
        for mapping in table.field_mappings:
            self._field_index[table_id][mapping.his_field_name] = mapping

        # Track active version
        if table.active:
            self._active_version[table_id] = version

    def get_active_mapping(self, table_id: str) -> Optional[MappingTableConfig]:
        """获取当前激活的映射表"""
        active_ver = self._active_version.get(table_id)
        if active_ver:
            key = f"{table_id}:{active_ver}"
            return self._version_index.get(key)
        return self._tables.get(table_id)

    def get_mapping_by_version(
        self, table_id: str, version: str
    ) -> Optional[MappingTableConfig]:
        """获取指定版本的映射表"""
        key = f"{table_id}:{version}"
        return self._version_index.get(key)

    def get_field_mapping(
        self, table_id: str, his_field_name: str
    ) -> Optional[FieldMappingConfig]:
        """获取指定字段的映射配置"""
        if table_id in self._field_index:
            return self._field_index[table_id].get(his_field_name)
        return None

    def list_table_ids(self) -> list[str]:
        """列出所有映射表ID"""
        return list(self._tables.keys())

    def list_mappings(self) -> list[dict]:
        """列出所有映射表（带激活状态）"""
        result = []
        for table_id, table in self._tables.items():
            active_ver = self._active_version.get(table_id)
            result.append({
                "table_id": table_id,
                "version": table.version,
                "active": table.version == active_ver if active_ver else False,
                "path": table.path,
                "effective_date": str(table.effective_date)
            })
        return result

    def activate_mapping(self, version: str) -> None:
        """激活指定版本的映射表"""
        for table_id, table in self._tables.items():
            if table.version == version:
                self._active_version[table_id] = version
                break

    def get_mapping(self, version: str) -> Optional[MappingTableConfig]:
        """获取指定版本的映射表（通过版本号查找）"""
        for table in self._tables.values():
            if table.version == version:
                return table
        return None

    def load(self, yaml_path: str) -> 'FieldMappingLoader':
        """从 YAML 文件加载映射表（兼容旧接口）"""
        from pathlib import Path
        import yaml
        path = Path(yaml_path)
        if not path.exists():
            raise FileNotFoundError(f"映射表文件不存在: {yaml_path}")
        with open(path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        if isinstance(data, list):
            for table_data in data:
                table = MappingTableConfig(**table_data)
                self.load_mapping_table(table)
        elif isinstance(data, dict):
            table = MappingTableConfig(**data)
            self.load_mapping_table(table)
        return self