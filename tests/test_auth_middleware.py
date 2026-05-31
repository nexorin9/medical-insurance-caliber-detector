"""
测试 API 鉴权中间件 stub
"""

import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient

from src.api.middleware import (
    API_KEY_ENABLED,
    JWT_ENABLED,
    APIKeyAuthMiddleware,
    JWTAuthMiddleware,
    register_auth_middleware,
    get_api_key_auth,
    get_jwt_auth,
    require_auth,
    _validate_api_key,
    _validate_jwt,
)


class TestValidateFunctions:
    """测试辅助验证函数"""

    def test_validate_api_key_valid(self):
        """测试有效的 API Key"""
        assert _validate_api_key("sk_" + "a" * 30) is True

    def test_validate_api_key_too_short(self):
        """测试过短的 API Key"""
        assert _validate_api_key("sk_short") is False

    def test_validate_api_key_wrong_prefix(self):
        """测试错误前缀的 API Key"""
        assert _validate_api_key("pk_" + "a" * 30) is False

    def test_validate_jwt_valid(self):
        """测试有效的 JWT Token"""
        assert _validate_jwt("a" * 25) is True

    def test_validate_jwt_too_short(self):
        """测试过短的 JWT Token"""
        assert _validate_jwt("short_token") is False


class TestAPIKeyMiddleware:
    """测试 API Key 鉴权中间件"""

    def test_api_key_disabled(self):
        """API Key 禁用时允许所有请求"""
        app = FastAPI()
        app.add_middleware(APIKeyAuthMiddleware)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 200

    def test_api_key_missing(self):
        """API Key 启用但未提供"""
        app = FastAPI()
        app.add_middleware(APIKeyAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=True, jwt_enabled=False)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 401
        assert response.json()["error"] == "API_KEY_REQUIRED"

    def test_api_key_invalid(self):
        """API Key 无效"""
        app = FastAPI()
        app.add_middleware(APIKeyAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=True, jwt_enabled=False)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test", headers={"X-API-Key": "invalid_key"})
        assert response.status_code == 401

    def test_api_key_valid(self):
        """API Key 有效"""
        app = FastAPI()
        app.add_middleware(APIKeyAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=True, jwt_enabled=False)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test", headers={"X-API-Key": "sk_" + "a" * 30})
        assert response.status_code == 200

    def test_health_endpoint_excluded(self):
        """健康检查端点排除鉴权"""
        app = FastAPI()
        app.add_middleware(APIKeyAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=True, jwt_enabled=False)

        @app.get("/health")
        async def health():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/health")
        assert response.status_code == 200


class TestJWTMiddleware:
    """测试 JWT 鉴权中间件"""

    def test_jwt_disabled(self):
        """JWT 禁用时允许所有请求"""
        app = FastAPI()
        app.add_middleware(JWTAuthMiddleware)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 200

    def test_jwt_missing(self):
        """JWT 启用但未提供"""
        app = FastAPI()
        app.add_middleware(JWTAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=False, jwt_enabled=True)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test")
        assert response.status_code == 401
        assert response.json()["error"] == "JWT_REQUIRED"

    def test_jwt_invalid(self):
        """JWT Token 无效"""
        app = FastAPI()
        app.add_middleware(JWTAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=False, jwt_enabled=True)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test", headers={"Authorization": "Bearer short"})
        assert response.status_code == 401

    def test_jwt_valid(self):
        """JWT Token 有效"""
        app = FastAPI()
        app.add_middleware(JWTAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=False, jwt_enabled=True)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test", headers={"Authorization": "Bearer " + "a" * 25})
        assert response.status_code == 200

    def test_jwt_wrong_scheme(self):
        """JWT 错误鉴权方式"""
        app = FastAPI()
        app.add_middleware(JWTAuthMiddleware)
        register_auth_middleware(app, api_key_enabled=False, jwt_enabled=True)

        @app.get("/test")
        async def test_endpoint():
            return {"status": "ok"}

        client = TestClient(app)
        response = client.get("/test", headers={"Authorization": "Basic " + "a" * 25})
        assert response.status_code == 401


class TestAuthDependencies:
    """测试鉴权依赖函数"""

    @pytest.mark.asyncio
    async def test_get_api_key_auth_disabled(self):
        """API Key 鉴权禁用时返回 None"""
        result = await get_api_key_auth(None)
        assert result is None

    @pytest.mark.asyncio
    async def test_get_jwt_auth_disabled(self):
        """JWT 鉴权禁用时返回 None - 需要 mock 全局 JWT_ENABLED 状态"""
        import src.api.middleware as m
        # 先保存原始值
        original_jwt_enabled = m.JWT_ENABLED
        try:
            m.JWT_ENABLED = False
            from unittest.mock import MagicMock
            credentials = None
            result = await get_jwt_auth(credentials)
            assert result is None
        finally:
            m.JWT_ENABLED = original_jwt_enabled


class TestRequireAuth:
    """测试组合鉴权依赖"""

    @pytest.mark.asyncio
    async def test_require_auth_both_disabled(self):
        """两种鉴权都禁用时允许访问"""
        import src.api.middleware as m
        original_api_key = m.API_KEY_ENABLED
        original_jwt = m.JWT_ENABLED
        try:
            m.API_KEY_ENABLED = False
            m.JWT_ENABLED = False
            result = await require_auth(None, None)
            assert result["auth_type"] == "none"
        finally:
            m.API_KEY_ENABLED = original_api_key
            m.JWT_ENABLED = original_jwt

    @pytest.mark.asyncio
    async def test_require_auth_api_key_success(self, monkeypatch):
        """API Key 鉴权成功"""
        import src.api.middleware as m
        monkeypatch.setattr(m, "API_KEY_ENABLED", True)
        monkeypatch.setattr(m, "JWT_ENABLED", False)
        result = await require_auth("sk_" + "a" * 30, None)
        assert result["auth_type"] == "api_key"

    @pytest.mark.asyncio
    async def test_require_auth_jwt_success(self, monkeypatch):
        """JWT 鉴权成功"""
        import src.api.middleware as m
        monkeypatch.setattr(m, "API_KEY_ENABLED", False)
        monkeypatch.setattr(m, "JWT_ENABLED", True)
        result = await require_auth(None, "a" * 25)
        assert result["auth_type"] == "jwt"

    @pytest.mark.asyncio
    async def test_require_auth_both_enabled_but_none_pass(self, monkeypatch):
        """两种鉴权都启用但都失败"""
        import src.api.middleware as m
        monkeypatch.setattr(m, "API_KEY_ENABLED", True)
        monkeypatch.setattr(m, "JWT_ENABLED", True)

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            await require_auth(None, None)
        assert exc_info.value.status_code == 401