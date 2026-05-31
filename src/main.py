"""FastAPI 主入口 - 医保口径偏差检测器 API 服务

挂载所有路由、配置中间件、启动日志、健康检查与 API 文档。
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router as health_router
from src.api.caliber_routes import router as caliber_router
from src.api.middleware import register_auth_middleware
from src.api.openapi import configure_openapi
from src.db.sqlite import SQLiteAuditLogger
from src.db.comparison_result import ComparisonResultStore

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化
    logger.info("初始化医保口径偏差检测器...")

    # 初始化审计日志库
    audit_logger = SQLiteAuditLogger(db_path="data/audit.db")
    audit_logger.init_db()
    logger.info("审计日志库初始化完成")

    # 初始化比对结果存储
    result_store = ComparisonResultStore(db_path="data/comparison_results.db")
    logger.info("比对结果存储初始化完成")

    # 将实例存入 app state
    app.state.audit_logger = audit_logger
    app.state.result_store = result_store

    logger.info("医保口径偏差检测器启动完成")
    yield

    # 关闭时清理
    logger.info("关闭医保口径偏差检测器...")


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用"""
    app = FastAPI(
        title="医保口径偏差检测器",
        version="1.0.0",
        description="""
        医保口径偏差检测器 API 服务

        功能：
        - 口径规则解析与管理
        - HIS 结算数据与官方口径比对
        - 偏差检测与分类
        - 对账报告生成
        - 申诉材料草稿

        目标用户：医保办、信息科、医务部
        """,
        lifespan=lifespan,
    )

    # 配置 OpenAPI 文档
    configure_openapi(app)

    # 配置 CORS（允许内网跨域）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 生产环境应限制为内网地址
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册鉴权中间件（stub）
    register_auth_middleware(app)

    # 注册路由
    app.include_router(health_router, tags=["健康检查"])
    app.include_router(caliber_router, prefix="/api/v1", tags=["口径规则管理"])
    # 注意：field_mapper, comparison_engine, report_generator 的路由
    # 需要在各自模块的 routes.py 中定义并在此处注册

    return app


# 创建应用实例
app = create_app()


@app.get("/", tags=["根路径"])
async def root():
    """根路径"""
    return {
        "service": "医保口径偏差检测器",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    logger.info("启动医保口径偏差检测器 API 服务...")
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )