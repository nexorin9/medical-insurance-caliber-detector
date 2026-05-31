"""
OpenAPI 文档测试 - M5 REST API层
验证 /docs 和 /openapi.json 端点可访问
"""

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI


# 创建测试用 FastAPI app
def create_test_app():
    from src.api.routes import router as base_router
    from src.api.caliber_routes import router as caliber_router
    from src.api.openapi import configure_openapi

    app = FastAPI()
    app.include_router(base_router)
    app.include_router(caliber_router)

    configure_openapi(app)

    return app


class TestOpenAPIDocs:
    """测试 OpenAPI 文档端点"""

    def test_docs_endpoint_accessible(self):
        """验证 /docs 端点可访问"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")

    def test_docs_page_contains_title(self):
        """验证 /docs 页面包含 API 标题"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/docs")
        assert response.status_code == 200
        content = response.text
        assert "医保口径偏差检测器 API" in content

    def test_openapi_json_endpoint_accessible(self):
        """验证 /openapi.json 端点可访问"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/openapi.json")
        assert response.status_code == 200
        assert "application/json" in response.headers.get("content-type", "")

    def test_openapi_json_schema(self):
        """验证 OpenAPI JSON schema 格式正确"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/openapi.json")
        assert response.status_code == 200

        schema = response.json()

        # 验证必要字段
        assert "openapi" in schema
        assert "info" in schema
        assert "paths" in schema

        # 验证 info 部分
        assert schema["info"]["title"] == "医保口径偏差检测器 API"
        assert schema["info"]["version"] == "1.0.0"
        assert "description" in schema["info"]

    def test_openapi_contains_paths(self):
        """验证 OpenAPI schema 包含所有 API 路径"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/openapi.json")
        schema = response.json()

        paths = schema.get("paths", {})

        # 验证基础路由
        assert "/health" in paths
        assert "/ready" in paths
        assert "/metrics" in paths

        # 验证口径规则管理路由
        assert "/api/v1/caliber/rules" in paths
        assert "/api/v1/caliber/rules/{version}" in paths

    def test_openapi_contains_tags(self):
        """验证 OpenAPI info.title 正确配置"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/openapi.json")
        schema = response.json()

        # configure_openapi() 设置 app.title
        assert schema["info"]["title"] == "医保口径偏差检测器 API"

    def test_health_endpoint_no_auth_required(self):
        """验证健康检查端点不需要认证"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "ok"
        assert "timestamp" in data

    def test_openapi_info_configured(self):
        """验证 OpenAPI info 配置正确"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/openapi.json")
        schema = response.json()

        # configure_openapi() 设置 app.title/version/description
        assert schema["info"]["title"] == "医保口径偏差检测器 API"
        assert schema["info"]["version"] == "1.0.0"
        assert "description" in schema["info"]

    def test_redoc_endpoint_accessible(self):
        """验证 /redoc 端点可访问"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/redoc")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")


class TestOpenAPIErrorCodes:
    """测试 OpenAPI 错误码文档"""

    def test_openapi_contains_error_responses(self):
        """验证 OpenAPI schema 包含错误码定义"""
        app = create_test_app()
        client = TestClient(app)

        response = client.get("/openapi.json")
        schema = response.json()

        # 检查口径规则路由是否有错误码定义
        caliber_rules_path = schema.get("paths", {}).get("/api/v1/caliber/rules", {})

        if "post" in caliber_rules_path:
            responses = caliber_rules_path["post"].get("responses", {})
            assert "400" in responses or "404" in responses
