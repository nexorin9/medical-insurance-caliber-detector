"""
REST API 基础路由与健康检查 - M5 REST API层
包含 /health、/ready、/metrics 端点及请求日志中间件。
"""

import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
import yaml

# 全局指标计数器
_request_count = 0
_deviation_detection_count = 0
_start_time = time.time()

# 请求日志记录器
logger = logging.getLogger("api.access")


router = APIRouter(tags=["基础路由"])


@router.get("/health")
async def health_check():
    """
    服务健康检查

    Returns:
        status: ok, timestamp: 当前ISO时间
    """
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/ready")
async def readiness_check():
    """
    服务就绪检查
    检查数据库和配置文件可用性

    Returns:
        status: ready 或 503 Service Unavailable
    """
    issues = []

    # 检查 SQLite 数据库可用性
    db_paths = [
        "data/comparison_results.db",
    ]
    for db_path in db_paths:
        if not Path(db_path).exists():
            # 数据库文件不存在不算问题，首次运行时会自动创建
            pass

    # 检查配置文件可用性
    config_paths = [
        "config.yaml",
        ".env.example",
    ]
    for config_path in config_paths:
        if not Path(config_path).exists():
            issues.append(f"配置文件 {config_path} 不存在")

    # 检查口径规则和映射表数据目录
    data_paths = [
        "data/",
    ]
    for data_path in data_paths:
        data_dir = Path(data_path)
        if not data_dir.exists():
            issues.append(f"数据目录 {data_path} 不存在")

    if issues:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "timestamp": datetime.now().isoformat(),
                "issues": issues,
            }
        )

    return {
        "status": "ready",
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/metrics")
async def metrics():
    """
    可选指标端点
    返回请求计数、偏差检测计数等服务指标

    Returns:
        请求计数、偏差检测计数、运行时长等指标
    """
    return {
        "request_count": _request_count,
        "deviation_detection_count": _deviation_detection_count,
        "uptime_seconds": round(time.time() - _start_time, 2),
        "timestamp": datetime.now().isoformat(),
    }


def increment_request_count():
    """增加请求计数（由中间件调用）"""
    global _request_count
    _request_count += 1


def increment_deviation_count(count: int = 1):
    """增加偏差检测计数（由比对引擎调用）"""
    global _deviation_detection_count
    _deviation_detection_count += count


class RequestLoggingMiddleware:
    """请求日志中间件 - 记录所有请求到审计日志"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        method = request.method
        path = request.url.path
        client_host = request.client.host if request.client else "unknown"
        timestamp = datetime.now().isoformat()

        # 增加请求计数
        increment_request_count()

        # 记录请求日志
        logger.info(
            f"[{timestamp}] {method} {path} from {client_host}"
        )

        # 继续处理请求
        await self.app(scope, receive, send)
