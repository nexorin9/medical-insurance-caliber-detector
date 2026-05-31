"""
字段映射引擎映射执行器
将 HIS 结算数据中的私有字段映射到标准口径字段
"""

import datetime as dt
from typing import Any, Optional

from src.field_mapper.models import (
    DataType,
    FieldMappingConfig,
    FieldMappingLoader,
)


class MappingResult:
    """映射结果"""

    def __init__(self):
        self.mapped_fields: dict[str, Any] = {}
        self.unmapped_fields: list[str] = []
        self.transformed_fields: list[str] = []
        self.errors: list[str] = []

    def add_mapped(self, caliber_field: str, value: Any):
        self.mapped_fields[caliber_field] = value

    def add_unmapped(self, his_field: str):
        self.unmapped_fields.append(his_field)

    def add_transformed(self, field_name: str):
        self.transformed_fields.append(field_name)

    def add_error(self, field_name: str, error: str):
        self.errors.append(f"{field_name}: {error}")

    def is_success(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> dict:
        return {
            "mapped_fields": self.mapped_fields,
            "unmapped_fields": self.unmapped_fields,
            "transformed_fields": self.transformed_fields,
            "errors": self.errors,
            "success": self.is_success()
        }


class FieldMapper:
    """字段映射执行器"""

    def __init__(self, loader: FieldMappingLoader):
        self._loader = loader

    def map_record(
        self,
        table_id: str,
        his_record: dict[str, Any],
        version: Optional[str] = None
    ) -> MappingResult:
        """
        映射单条记录

        Args:
            table_id: 映射表ID
            his_record: HIS 记录（字段名: 值）
            version: 可选，指定映射表版本

        Returns:
            MappingResult 映射结果
        """
        result = MappingResult()

        # Get mapping table
        if version:
            table = self._loader.get_mapping_by_version(table_id, version)
        else:
            table = self._loader.get_active_mapping(table_id)

        if table is None:
            result.add_error("table", f"映射表不存在: {table_id}")
            return result

        # Process each HIS field
        for his_field, value in his_record.items():
            mapping = self._loader.get_field_mapping(table_id, his_field)

            if mapping is None:
                result.add_unmapped(his_field)
                continue

            # Get target caliber field name
            caliber_field = mapping.caliber_field_name

            # Apply type conversion and transform
            try:
                converted_value = self._convert_value(value, mapping)
                result.add_mapped(caliber_field, converted_value)

                if mapping.transform_rule:
                    result.add_transformed(caliber_field)
            except Exception as e:
                result.add_error(his_field, f"转换失败: {e}")

        return result

    def map_batch(
        self,
        table_id: str,
        his_records: list[dict[str, Any]],
        version: Optional[str] = None
    ) -> list[MappingResult]:
        """
        批量映射记录

        Args:
            table_id: 映射表ID
            his_records: HIS 记录列表
            version: 可选，指定映射表版本

        Returns:
            映射结果列表
        """
        return [self.map_record(table_id, record, version) for record in his_records]

    def _convert_value(
        self,
        value: Any,
        mapping: FieldMappingConfig
    ) -> Any:
        """
        数据类型转换

        Args:
            value: 原始值
            mapping: 映射配置

        Returns:
            转换后的值
        """
        # Handle None
        if value is None:
            return mapping.default_value

        # Type conversion first, THEN apply transform rules on converted value
        his_type = mapping.his_data_type
        caliber_type = mapping.caliber_data_type

        # If types match, skip type conversion (apply transform only)
        if his_type == caliber_type:
            if mapping.transform_rule:
                return self._apply_transform(value, mapping.transform_rule)
            return value

        # Type conversion (string to date, decimal, etc.)
        if his_type == DataType.STRING:
            if caliber_type == DataType.DATE:
                value = self._parse_date(value)
            elif caliber_type == DataType.DATETIME:
                value = self._parse_datetime(value)
            elif caliber_type == DataType.INTEGER:
                value = int(value)
            elif caliber_type == DataType.DECIMAL:
                value = float(value)
        elif his_type in (DataType.INTEGER, DataType.DECIMAL):
            if caliber_type == DataType.STRING:
                value = str(value)

        # Apply transform rule after type conversion
        if mapping.transform_rule:
            value = self._apply_transform(value, mapping.transform_rule)

        return value

    def _apply_transform(self, value: Any, transform_rule: str) -> Any:
        """
        应用转换规则

        Args:
            value: 输入值
            transform_rule: 转换规则名称

        Returns:
            转换后的值
        """
        # Built-in transform rules
        if transform_rule == "parse_date":
            return self._parse_date(value)
        elif transform_rule == "parse_datetime":
            return self._parse_datetime(value)
        elif transform_rule == "strip":
            return str(value).strip() if value else value
        elif transform_rule == "upper":
            return str(value).upper() if value else value
        elif transform_rule == "lower":
            return str(value).lower() if value else value

        # Unknown transform, return as-is
        return value

    def _parse_date(self, value: Any) -> Optional[dt.date]:
        """解析日期"""
        if value is None:
            return None
        # Check for datetime.datetime first (it's not a subclass of date in terms of isinstance)
        if isinstance(value, dt.datetime):
            return value.date()
        if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
            return value

        # Try common date formats
        formats = [
            "%Y-%m-%d",
            "%Y/%m/%d",
            "%Y%m%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
        ]
        value_str = str(value)
        for fmt in formats:
            try:
                return dt.datetime.strptime(value_str, fmt).date()
            except ValueError:
                continue

        return None

    def _parse_datetime(self, value: Any) -> Optional[dt.datetime]:
        """解析日期时间"""
        if value is None:
            return None
        if isinstance(value, dt.datetime):
            return value

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y%m%d%H%M%S",
        ]
        value_str = str(value)
        for fmt in formats:
            try:
                return dt.datetime.strptime(value_str, fmt)
            except ValueError:
                continue

        return None

        return None