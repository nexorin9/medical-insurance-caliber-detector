"""
OpenAPI 文档配置 - M5 REST API层
配置 FastAPI OpenAPI info、错误码文档、路由示例。
"""

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from typing import Any


# ============ OpenAPI Info 配置 ============

OPENAPI_TITLE = "医保口径偏差检测器 API"
OPENAPI_VERSION = "1.0.0"
OPENAPI_DESCRIPTION = """
## 概述

医保口径偏差检测器用于对比HIS医保结算数据与官方口径文档，
自动标注偏差，生成对账说明与申诉材料草稿，实现「数据口径自主解释」。

## 目标用户

- **医保办**：月度/季度对账，发现统计口径差异
- **信息科**：配置字段映射、自检接口规格
- **医务部/质控办**：查阅历史对账记录，准备飞行检查举证材料

## 核心功能

- 单笔/批量结算数据比对
- 口径规则管理（上传、查询、删除）
- 字段映射管理（导入、激活版本）
- 偏差报告生成（JSON/HTML/申诉草稿）
- 审计日志查询

## 认证说明

当前版本鉴权为 stub 占位实现，默认不启用。
生产环境接入请参考 `src/api/AUTH_STUB.md`。

## 错误码

| 状态码 | 说明 | 常见原因 |
|--------|------|----------|
| 400 | 请求格式错误 | JSON解析失败、参数校验失败、文件格式不支持 |
| 401 | 认证失败 | 未提供API Key或JWT Token、Token无效 |
| 403 | 权限不足 | API Key或JWT Token权限不足 |
| 404 | 资源不存在 | 批次ID不存在、规则版本不存在 |
| 409 | 资源冲突 | 规则版本已存在（需先删除再上传） |
| 422 | 请求体验证失败 | 请求体数据结构不符合API规范 |
| 500 | 服务器内部错误 | 比对引擎异常、数据处理异常 |
| 503 | 服务不可用 | 数据库未就绪、配置文件缺失 |
"""


# ============ 错误码响应示例 ============

ERROR_400_EXAMPLE = {
    "detail": "规则格式错误：缺少必填字段 rule_name"
}

ERROR_401_EXAMPLE = {
    "detail": {
        "error": "API_KEY_REQUIRED",
        "message": "请在请求头中提供 X-API-Key"
    }
}

ERROR_403_EXAMPLE = {
    "detail": {
        "error": "PERMISSION_DENIED",
        "message": "当前API Key没有访问此端点的权限"
    }
}

ERROR_404_EXAMPLE = {
    "detail": "批次 BATCH_20240101_000000 不存在"
}

ERROR_409_EXAMPLE = {
    "detail": "规则版本 2024.1 已存在，请先删除再上传或使用新版本号"
}

ERROR_422_EXAMPLE = {
    "detail": [
        {
            "loc": ["body", "page"],
            "msg": "ensure this value is greater than or equal to 1",
            "type": "value_error"
        }
    ]
}

ERROR_500_EXAMPLE = {
    "detail": "比对失败：口径规则未加载"
}

ERROR_503_EXAMPLE = {
    "detail": {
        "status": "not_ready",
        "issues": ["配置文件 config.yaml 不存在"]
    }
}


# ============ OpenAPI 响应描述 ============

RESPONSES = {
    "400": {
        "description": "请求格式错误",
        "content": {
            "application/json": {
                "example": ERROR_400_EXAMPLE
            }
        }
    },
    "401": {
        "description": "认证失败",
        "content": {
            "application/json": {
                "example": ERROR_401_EXAMPLE
            }
        }
    },
    "403": {
        "description": "权限不足",
        "content": {
            "application/json": {
                "example": ERROR_403_EXAMPLE
            }
        }
    },
    "404": {
        "description": "资源不存在",
        "content": {
            "application/json": {
                "example": ERROR_404_EXAMPLE
            }
        }
    },
    "409": {
        "description": "资源冲突",
        "content": {
            "application/json": {
                "example": ERROR_409_EXAMPLE
            }
        }
    },
    "422": {
        "description": "请求体验证失败",
        "content": {
            "application/json": {
                "example": ERROR_422_EXAMPLE
            }
        }
    },
    "500": {
        "description": "服务器内部错误",
        "content": {
            "application/json": {
                "example": ERROR_500_EXAMPLE
            }
        }
    },
    "503": {
        "description": "服务不可用",
        "content": {
            "application/json": {
                "example": ERROR_503_EXAMPLE
            }
        }
    },
}


# ============ 辅助函数 ============

def get_openapi_schema(
    title: str = OPENAPI_TITLE,
    version: str = OPENAPI_VERSION,
    description: str = OPENAPI_DESCRIPTION,
    routes: list = None
) -> dict[str, Any]:
    """
    获取自定义 OpenAPI schema

    Args:
        title: API 标题
        version: API 版本
        description: API 描述
        routes: FastAPI 路由列表

    Returns:
        OpenAPI schema 字典
    """
    if routes is None:
        return {
            "title": title,
            "version": version,
            "description": description,
        }

    openapi_schema = get_openapi(
        title=title,
        version=version,
        description=description,
        routes=routes,
    )

    # 添加服务器信息
    openapi_schema["servers"] = [
        {
            "url": "/",
            "description": "本地服务"
        }
    ]

    # 添加标签描述
    openapi_schema["tags"] = [
        {
            "name": "基础路由",
            "description": "服务健康检查与指标端点"
        },
        {
            "name": "口径规则管理",
            "description": "官方口径规则的上传、查询、删除"
        },
        {
            "name": "映射表管理",
            "description": "HIS字段到标准口径字段的映射配置"
        },
        {
            "name": "比对执行",
            "description": "单笔或批量结算数据比对"
        },
        {
            "name": "报告管理",
            "description": "偏差报告下载与申诉材料生成"
        },
    ]

    return openapi_schema


def configure_openapi(app: FastAPI) -> FastAPI:
    """
    配置 FastAPI 应用的 OpenAPI 文档

    Args:
        app: FastAPI 应用实例

    Returns:
        配置后的 FastAPI 应用
    """
    app.title = OPENAPI_TITLE
    app.version = OPENAPI_VERSION
    app.description = OPENAPI_DESCRIPTION

    return app


def add_examples_to_route(route: dict, examples: dict) -> dict:
    """
    为路由添加示例

    Args:
        route: 路由配置字典
        examples: 示例字典

    Returns:
        添加示例后的路由配置
    """
    if "requestBody" in route:
        if "content" in route["requestBody"]:
            for media_type, content in route["requestBody"]["content"].items():
                if "schema" in content:
                    content["example"] = examples.get(media_type, examples.get("application/json"))

    return route
