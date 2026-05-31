"""
API 鉴权中间件 stub - M5 REST API层
提供 API Key 和 JWT 鉴权的占位实现，支持配置启用/禁用。
"""

import logging
from typing import Optional

from fastapi import Request, HTTPException, Depends
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger("api.auth")


# ============ 鉴权配置 ============

API_KEY_ENABLED = False  # 默认禁用，可通过环境变量启用
JWT_ENABLED = False       # 默认禁用，可通过环境变量启用

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)
JWT_HEADER = HTTPBearer(auto_error=False)


# ============ 鉴权错误响应 ============

class AuthenticationError(Exception):
    """鉴权错误"""
    def __init__(self, message: str, error_code: str = "AUTH_FAILED"):
        self.message = message
        self.error_code = error_code
        super().__init__(message)


# ============ 鉴权依赖函数 ============

async def get_api_key_auth(
    api_key: Optional[str] = Depends(API_KEY_HEADER),
) -> Optional[str]:
    """
    API Key 鉴权依赖函数

    如果 API Key 鉴权启用，检查请求头中的 X-API-Key。
    如果未提供或无效，抛出 401 错误。

    Args:
        api_key: API Key 请求头值

    Returns:
        有效的 API Key

    Raises:
        HTTPException: 401 鉴权失败
    """
    if not API_KEY_ENABLED:
        return None

    if api_key is None:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "API_KEY_REQUIRED",
                "message": "请在请求头中提供 X-API-Key",
            }
        )

    # 验证 API Key（生产环境应连接密钥服务验证）
    if not _validate_api_key(api_key):
        raise HTTPException(
            status_code=401,
            detail={
                "error": "INVALID_API_KEY",
                "message": "API Key 无效",
            }
        )

    return api_key


async def get_jwt_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(JWT_HEADER),
) -> Optional[str]:
    """
    JWT Bearer 鉴权依赖函数

    如果 JWT 鉴权启用，检查 Authorization: Bearer JWT。
    如果未提供或无效，抛出 401 错误。

    Args:
        credentials: Bearer 凭证

    Returns:
        有效的 JWT Token

    Raises:
        HTTPException: 401 鉴权失败
    """
    if not JWT_ENABLED:
        return None

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "JWT_REQUIRED",
                "message": "请在请求头中提供 Authorization: Bearer <token>",
            }
        )

    # 验证 JWT（生产环境应验证签名和过期时间）
    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail={
                "error": "INVALID_AUTH_SCHEME",
                "message": "仅支持 Bearer 鉴权方式",
            }
        )

    token = credentials.credentials
    if not _validate_jwt(token):
        raise HTTPException(
            status_code=401,
            detail={
                "error": "INVALID_JWT",
                "message": "JWT Token 无效或已过期",
            }
        )

    return token


# ============ 辅助验证函数（生产环境需替换）============

def _validate_api_key(api_key: str) -> bool:
    """
    验证 API Key

    生产环境应连接密钥服务或数据库验证。
    当前 stub 实现：接受以 "sk_" 开头的任意字符串作为有效 Key。

    Args:
        api_key: API Key 值

    Returns:
        是否有效
    """
    # Stub 实现：接受以 "sk_" 开头的 Key
    return api_key.startswith("sk_") and len(api_key) >= 32


def _validate_jwt(token: str) -> bool:
    """
    验证 JWT Token

    生产环境应验证签名、过期时间、发行者等。
    当前 stub 实现：接受长度大于 20 的任意字符串作为有效 Token。

    Args:
        token: JWT Token 值

    Returns:
        是否有效
    """
    # Stub 实现：接受长度大于 20 的 Token
    return len(token) > 20


# ============ 组合鉴权依赖 ============

async def require_auth(
    api_key: Optional[str] = Depends(get_api_key_auth),
    jwt: Optional[str] = Depends(get_jwt_auth),
) -> dict:
    """
    组合鉴权依赖

    至少需要一种鉴权方式通过。
    适用于需要较强安全性但接受多种鉴权方式的端点。

    Returns:
        包含已通过鉴权信息的字典

    Raises:
        HTTPException: 401 所有鉴权方式均失败
    """
    # 如果两种鉴权都禁用，则允许访问
    if not API_KEY_ENABLED and not JWT_ENABLED:
        return {"auth_type": "none"}

    # 检查是否有任一鉴权通过
    if api_key:
        return {"auth_type": "api_key", "key_prefix": api_key[:8]}
    if jwt:
        return {"auth_type": "jwt", "token_prefix": jwt[:8]}

    # 都没有通过
    raise HTTPException(
        status_code=401,
        detail={
            "error": "AUTH_REQUIRED",
            "message": "请提供有效的 API Key 或 JWT Token",
        }
    )


# ============ 中间件实现 ============

class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """
    API Key 鉴权中间件

    检查所有请求头中的 X-API-Key（除 /health 和 /ready 外）。
    需要在 app 中注册为中间件。
    """

    EXCLUDED_PATHS = {"/health", "/ready", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        if not API_KEY_ENABLED:
            return await call_next(request)

        # 排除不需要鉴权的路径
        if request.url.path in self.EXCLUDED_PATHS:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        if not api_key or not _validate_api_key(api_key):
            return JSONResponse(
                status_code=401,
                content={
                    "error": "API_KEY_REQUIRED",
                    "message": "请在请求头中提供有效的 X-API-Key",
                }
            )

        return await call_next(request)


class JWTAuthMiddleware(BaseHTTPMiddleware):
    """
    JWT Bearer 鉴权中间件

    检查 Authorization: Bearer Token（除 /health 和 /ready 外）。
    需要在 app 中注册为中间件。
    """

    EXCLUDED_PATHS = {"/health", "/ready", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        if not JWT_ENABLED:
            return await call_next(request)

        # 排除不需要鉴权的路径
        if request.url.path in self.EXCLUDED_PATHS:
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return JSONResponse(
                status_code=401,
                content={
                    "error": "JWT_REQUIRED",
                    "message": "请在请求头中提供 Authorization: Bearer <token>",
                }
            )

        try:
            scheme, token = auth_header.split(" ", 1)
        except ValueError:
            return JSONResponse(
                status_code=401,
                content={
                    "error": "INVALID_AUTH_HEADER",
                    "message": "Authorization 头格式错误，应为 'Bearer <token>'",
                }
            )

        if scheme.lower() != "bearer" or not _validate_jwt(token):
            return JSONResponse(
                status_code=401,
                content={
                    "error": "INVALID_JWT",
                    "message": "JWT Token 无效或已过期",
                }
            )

        return await call_next(request)


# ============ 中间件注册辅助函数 ============

def register_auth_middleware(app, api_key_enabled: bool = False, jwt_enabled: bool = False):
    """
    注册鉴权中间件到 FastAPI app

    Args:
        app: FastAPI 应用实例
        api_key_enabled: 是否启用 API Key 鉴权
        jwt_enabled: 是否启用 JWT 鉴权
    """
    global API_KEY_ENABLED, JWT_ENABLED
    API_KEY_ENABLED = api_key_enabled
    JWT_ENABLED = jwt_enabled

    # 注册中间件（按逆序执行，所以 JWT 中间件先注册先执行）
    if jwt_enabled:
        app.add_middleware(JWTAuthMiddleware)
        logger.info("JWT 鉴权中间件已启用")

    if api_key_enabled:
        app.add_middleware(APIKeyAuthMiddleware)
        logger.info("API Key 鉴权中间件已启用")

    if not api_key_enabled and not jwt_enabled:
        logger.info("鉴权中间件未启用（两种鉴权方式均禁用）")


# ============ 配置说明文档 ============

AUTH_STUB_DOC = """
# 鉴权中间件扩展指南

## 当前状态

当前实现为 **stub 占位版本**，默认两种鉴权方式均禁用。
仅当显式配置启用时，中间件才会执行实际鉴权。

## 启用方式

### API Key 鉴权

1. 设置环境变量或配置项启用 API Key 鉴权
2. 在请求头中添加 `X-API-Key: <your-api-key>`
3. 生产环境应连接密钥服务验证 Key 的有效性

### JWT 鉴权

1. 设置环境变量或配置项启用 JWT 鉴权
2. 在请求头中添加 `Authorization: Bearer <your-jwt-token>`
3. 生产环境应验证 JWT 签名（使用 RS256/HS256）、过期时间、发行者等

## 生产环境改造建议

1. **密钥管理**：
   - API Key 存储在密钥服务（如 AWS Secrets Manager、HashiCorp Vault）
   - JWT 签名密钥安全存储和轮换

2. **验证逻辑**：
   - API Key：连接密钥服务验证，添加 Key 元数据查询（创建时间、权限范围）
   - JWT：验证签名、过期时间、发行者、受众等

3. **权限控制**：
   - 添加基于 Key/Token 的权限范围检查
   - 支持按接口路径或操作类型细粒度授权

4. **审计日志**：
   - 记录所有鉴权尝试（成功和失败）
   - 记录异常的鉴权请求特征（用于安全分析）

5. **限流防护**：
   - 鉴权失败后限流，防止暴力破解
   - 添加 IP 白名单/黑名单

## 依赖注入 vs 中间件

- **依赖注入**（Depends）：适合细粒度控制，可指定特定端点需要鉴权
- **中间件**：适合全局控制，一次性为所有请求添加鉴权检查

当前实现两种方式均提供，可根据业务需求选择。
"""