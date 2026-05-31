"""
字段映射引擎 YAML 配置加载器
"""

import yaml
from pathlib import Path
from typing import Optional

from src.field_mapper.models import (
    FieldMappingLoader,
    MappingTableConfig,
)


class YAMLLoadError(Exception):
    """YAML 加载错误"""
    pass


class FieldMappingYAMLLoader:
    """字段映射 YAML 加载器"""

    def __init__(self):
        self._loader = FieldMappingLoader()

    def load_mapping(self, yaml_path: str) -> FieldMappingLoader:
        """
        从 YAML 文件加载映射表

        Args:
            yaml_path: YAML 文件路径

        Returns:
            FieldMappingLoader 实例

        Raises:
            YAMLLoadError: 加载失败
        """
        path = Path(yaml_path)
        if not path.exists():
            raise YAMLLoadError(f"映射表文件不存在: {yaml_path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise YAMLLoadError(f"YAML 解析失败: {e}")
        except Exception as e:
            raise YAMLLoadError(f"文件读取失败: {e}")

        if data is None:
            raise YAMLLoadError("YAML 文件为空")

        try:
            if isinstance(data, list):
                # Multiple tables in one file
                for table_data in data:
                    # Handle 'mappings' -> 'field_mappings' backward compatibility
                    if 'mappings' in table_data and 'field_mappings' not in table_data:
                        table_data['field_mappings'] = table_data.pop('mappings')
                    table = MappingTableConfig(**table_data)
                    self._loader.load_mapping_table(table)
            elif isinstance(data, dict):
                # Single table
                # Handle 'mappings' -> 'field_mappings' backward compatibility
                if 'mappings' in data and 'field_mappings' not in data:
                    data['field_mappings'] = data.pop('mappings')
                table = MappingTableConfig(**data)
                self._loader.load_mapping_table(table)
            else:
                raise YAMLLoadError(f"不支持的 YAML 数据格式: {type(data)}")

            return self._loader
        except Exception as e:
            raise YAMLLoadError(f"映射表数据验证失败: {e}")

    def load_mapping_from_string(self, yaml_content: str) -> FieldMappingLoader:
        """
        从 YAML 字符串加载映射表

        Args:
            yaml_content: YAML 内容字符串

        Returns:
            FieldMappingLoader 实例
        """
        try:
            data = yaml.safe_load(yaml_content)
        except yaml.YAMLError as e:
            raise YAMLLoadError(f"YAML 解析失败: {e}")

        if data is None:
            raise YAMLLoadError("YAML 内容为空")

        try:
            if isinstance(data, list):
                for table_data in data:
                    # Handle 'mappings' -> 'field_mappings' backward compatibility
                    if 'mappings' in table_data and 'field_mappings' not in table_data:
                        table_data['field_mappings'] = table_data.pop('mappings')
                    table = MappingTableConfig(**table_data)
                    self._loader.load_mapping_table(table)
            elif isinstance(data, dict):
                # Handle 'mappings' -> 'field_mappings' backward compatibility
                if 'mappings' in data and 'field_mappings' not in data:
                    data['field_mappings'] = data.pop('mappings')
                table = MappingTableConfig(**data)
                self._loader.load_mapping_table(table)
            else:
                raise YAMLLoadError(f"不支持的 YAML 数据格式: {type(data)}")

            return self._loader
        except Exception as e:
            raise YAMLLoadError(f"映射表数据验证失败: {e}")

    def reload_mapping(self, yaml_path: str) -> FieldMappingLoader:
        """
        重新加载映射表（先清空现有数据）

        Args:
            yaml_path: YAML 文件路径

        Returns:
            FieldMappingLoader 实例
        """
        # Create new loader to clear existing data
        self._loader = FieldMappingLoader()
        return self.load_mapping(yaml_path)

    def get_active_mapping(self, table_id: str) -> Optional[MappingTableConfig]:
        """获取激活的映射表"""
        return self._loader.get_active_mapping(table_id)

    def get_mapping_by_version(self, table_id: str, version: str) -> Optional[MappingTableConfig]:
        """获取指定版本的映射表"""
        return self._loader.get_mapping_by_version(table_id, version)

    def list_table_ids(self) -> list[str]:
        """列出所有映射表ID"""
        return self._loader.list_table_ids()

    def load_mapping_table(self, table: MappingTableConfig) -> None:
        """直接加载 MappingTableConfig 对象"""
        self._loader.load_mapping_table(table)

    def get_field_mapping(
        self, table_id: str, his_field_name: str
    ):
        """获取指定字段的映射配置"""
        return self._loader.get_field_mapping(table_id, his_field_name)