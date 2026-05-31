"""
字段映射引擎 REST API 路由
映射表管理接口
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
import yaml

from src.field_mapper.models import (
    MappingTableConfig,
    FieldMappingLoader,
)
from src.field_mapper.loader import (
    FieldMappingYAMLLoader,
    YAMLLoadError,
)


router = APIRouter(prefix="/api/v1/mappings", tags=["映射表管理"])

# 全局映射表加载器实例（内存存储）
_mapping_loader = FieldMappingYAMLLoader()


@router.get("")
async def list_mappings():
    """
    返回映射表列表

    Returns:
        映射表ID列表及基本信息
    """
    table_ids = _mapping_loader.list_table_ids()
    result = []
    for table_id in table_ids:
        table = _mapping_loader.get_active_mapping(table_id)
        if table:
            result.append({
                "table_id": table.table_id,
                "table_name": table.table_name,
                "version": table.version,
                "effective_date": str(table.effective_date),
                "expiration_date": str(table.expiration_date) if table.expiration_date else None,
                "description": table.description,
                "field_count": len(table.field_mappings),
            })
    return {"mappings": result, "total": len(result)}


@router.get("/{version}")
async def get_mapping_by_version(version: str):
    """
    返回指定版本的映射表

    Args:
        version: 映射表版本号

    Returns:
        映射表详情
    """
    # version format: table_id:version (e.g., HIS_SETTLEMENT:1.0)
    if ":" not in version:
        raise HTTPException(
            status_code=400,
            detail="version 参数格式应为 table_id:version，例如 HIS_SETTLEMENT:1.0"
        )

    table_id, ver = version.split(":", 1)
    table = _mapping_loader.get_mapping_by_version(table_id, ver)

    if table is None:
        raise HTTPException(
            status_code=404,
            detail=f"映射表 {table_id}:{ver} 不存在"
        )

    return {
        "table_id": table.table_id,
        "table_name": table.table_name,
        "version": table.version,
        "effective_date": str(table.effective_date),
        "expiration_date": str(table.expiration_date) if table.expiration_date else None,
        "description": table.description,
        "mappings": [
            {
                "his_field_name": m.his_field_name,
                "caliber_field_name": m.caliber_field_name,
                "his_data_type": m.his_data_type.value,
                "caliber_data_type": m.caliber_data_type.value,
                "transform_rule": m.transform_rule,
                "default_value": m.default_value,
                "description": m.description,
            }
            for m in table.field_mappings
        ],
    }


@router.post("")
async def import_mapping(
    file: UploadFile = File(..., description="映射表 YAML 文件")
):
    """
    导入新映射表

    Args:
        file: YAML 格式的映射表文件

    Returns:
        导入结果
    """
    if not file.filename.endswith((".yaml", ".yml")):
        raise HTTPException(
            status_code=400,
            detail="只支持 .yaml 或 .yml 格式文件"
        )

    try:
        content = await file.read()
        yaml_content = content.decode("utf-8")
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"文件读取失败: {e}"
        )

    try:
        # 使用临时加载器验证格式
        from src.field_mapper.loader import FieldMappingYAMLLoader
        temp_loader = FieldMappingYAMLLoader()
        temp_loader.load_mapping_from_string(yaml_content)

        # 正式加载到全局加载器
        _mapping_loader.load_mapping_from_string(yaml_content)

        table_ids = temp_loader.list_table_ids()
        imported = []
        for table_id in table_ids:
            table = temp_loader.get_active_mapping(table_id)
            if table:
                imported.append({
                    "table_id": table.table_id,
                    "table_name": table.table_name,
                    "version": table.version,
                    "effective_date": str(table.effective_date),
                })

        return {
            "success": True,
            "message": f"成功导入 {len(imported)} 个映射表",
            "imported_tables": imported,
        }

    except YAMLLoadError as e:
        raise HTTPException(
            status_code=400,
            detail=f"映射表格式错误: {e}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"导入失败: {e}"
        )


@router.put("/{version}/activate")
async def activate_mapping_version(version: str):
    """
    激活指定版本的映射表

    Args:
        version: 映射表版本号（格式: table_id:version）

    Returns:
        激活结果
    """
    if ":" not in version:
        raise HTTPException(
            status_code=400,
            detail="version 参数格式应为 table_id:version，例如 HIS_SETTLEMENT:1.0"
        )

    table_id, ver = version.split(":", 1)

    # 获取指定版本
    table = _mapping_loader.get_mapping_by_version(table_id, ver)
    if table is None:
        raise HTTPException(
            status_code=404,
            detail=f"映射表 {table_id}:{ver} 不存在"
        )

    # 重新加载以更新激活状态（实际应用中可能有更复杂的激活逻辑）
    _mapping_loader.load_mapping_table(table)

    return {
        "success": True,
        "message": f"映射表 {table_id}:{ver} 已激活",
        "table_id": table_id,
        "version": ver,
    }


def _load_initial_mappings():
    """加载初始映射表（从配置文件）"""
    import os
    from pathlib import Path

    # 尝试从默认路径加载
    default_paths = [
        "data/sample_field_mapping.yaml",
        "config/sample_field_mapping.yaml",
    ]

    for path in default_paths:
        if Path(path).exists():
            try:
                _mapping_loader.load_mapping(path)
            except Exception:
                pass


# 启动时加载默认映射表
_load_initial_mappings()