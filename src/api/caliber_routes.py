"""
医保口径规则管理 REST API - M5 REST API层
包含 POST/GET/DELETE /api/v1/caliber/rules 端点
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Query
from pydantic import BaseModel, Field

from src.caliber_parser.parser import CaliberParser, CaliberParseError
from src.caliber_parser.schema import CaliberRulesDocument, CaliberRuleSchema, RuleLevel


router = APIRouter(prefix="/api/v1/caliber", tags=["口径规则管理"])


# 内存中规则存储（生产环境应使用数据库持久化）
_rules_storage: dict[str, CaliberRulesDocument] = {}
_parser = CaliberParser()


# ============ 请求/响应模型 ============

class CaliberRuleUploadResponse(BaseModel):
    """口径规则上传响应"""
    success: bool
    message: str
    version: Optional[str] = None
    rule_count: int = 0


class CaliberRuleListItem(BaseModel):
    """口径规则列表项"""
    document_id: str
    document_name: str
    publisher: str
    publish_date: date
    version: str
    rule_count: int
    effective_date: date
    expiration_date: Optional[date] = None


class CaliberRuleListResponse(BaseModel):
    """口径规则列表响应"""
    total: int
    rules: list[CaliberRuleListItem]


class CaliberRuleDetailResponse(BaseModel):
    """口径规则详情响应"""
    document_id: str
    document_name: str
    publisher: str
    publish_date: date
    version: str
    rules: list[CaliberRuleSchema]


class DeleteRuleResponse(BaseModel):
    """删除规则响应"""
    success: bool
    message: str
    deleted_version: Optional[str] = None


class ErrorResponse(BaseModel):
    """错误响应"""
    detail: str
    error_code: Optional[str] = None


# ============ API 路由 ============

@router.post(
    "/rules",
    response_model=CaliberRuleUploadResponse,
    responses={
        400: {"model": ErrorResponse, "description": "规则格式错误"},
        409: {"model": ErrorResponse, "description": "规则版本冲突"},
    },
)
async def upload_caliber_rules(
    file: UploadFile = File(..., description="口径规则文件（JSON 或 YAML）"),
):
    """
    上传口径规则

    支持 JSON 或 YAML 格式的文件上传。规则会经过 JSON Schema 验证，
    验证通过后存储到内存中（生产环境应持久化到数据库）。

    请求体:
        file: 口径规则文件

    返回:
        success: 上传是否成功
        message: 操作信息
        version: 规则版本号
        rule_count: 规则数量
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")

    suffix = file.filename.lower().split(".")[-1] if "." in file.filename else ""
    if suffix not in ("json", "yaml", "yml"):
        raise HTTPException(
            status_code=400,
            detail="仅支持 JSON 或 YAML 格式文件"
        )

    try:
        content = await file.read()
        if isinstance(content, bytes):
            content = content.decode("utf-8")

        import json as _json
        import yaml as _yaml

        try:
            if suffix in ("yaml", "yml"):
                data = _yaml.safe_load(content)
            else:
                data = _json.loads(content)
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"文件解析失败: {e}"
            )

        # 使用 Pydantic 验证数据结构
        try:
            rules_doc = CaliberRulesDocument(**data)
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"规则数据验证失败: {e}"
            )

        # 检查版本冲突
        version = rules_doc.rules[0].version if rules_doc.rules else None
        if version and version in _rules_storage:
            raise HTTPException(
                status_code=409,
                detail=f"规则版本 {version} 已存在，请先删除再上传或使用新版本号"
            )

        # 存储规则
        _rules_storage[rules_doc.rules[0].version if rules_doc.rules else rules_doc.document_id] = rules_doc

        return CaliberRuleUploadResponse(
            success=True,
            message="口径规则上传成功",
            version=version,
            rule_count=len(rules_doc.rules),
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"上传失败: {e}")


@router.get(
    "/rules",
    response_model=CaliberRuleListResponse,
)
async def list_caliber_rules(
    version: Optional[str] = Query(None, description="按版本过滤（可选）"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """
    获取口径规则列表

    返回已上传的规则列表，支持分页和版本过滤。

    查询参数:
        version: 可选，版本号过滤
        page: 页码（默认1）
        page_size: 每页数量（默认20，最大100）

    返回:
        total: 规则总数
        rules: 规则列表
    """
    all_rules: list[CaliberRuleListItem] = []

    for doc_key, doc in _rules_storage.items():
        for rule in doc.rules:
            all_rules.append(CaliberRuleListItem(
                document_id=doc.document_id,
                document_name=doc.document_name,
                publisher=doc.publisher,
                publish_date=doc.publish_date,
                version=rule.version,
                rule_count=len(doc.rules),
                effective_date=rule.effective_date,
                expiration_date=rule.expiration_date,
            ))

    # 版本过滤
    if version:
        all_rules = [r for r in all_rules if r.version == version]

    total = len(all_rules)

    # 分页
    start = (page - 1) * page_size
    end = start + page_size
    paginated_rules = all_rules[start:end]

    return CaliberRuleListResponse(
        total=total,
        rules=paginated_rules,
    )


@router.get(
    "/rules/{version}",
    response_model=CaliberRuleDetailResponse,
    responses={
        404: {"model": ErrorResponse, "description": "规则版本不存在"},
    },
)
async def get_caliber_rules_by_version(version: str):
    """
    获取指定版本的规则详情

    返回指定版本的完整规则信息。

    路径参数:
        version: 规则版本号

    返回:
        document_id: 文档ID
        document_name: 文档名称
        publisher: 发布机构
        publish_date: 发布日期
        version: 版本号
        rules: 规则详情列表
    """
    if version not in _rules_storage:
        raise HTTPException(
            status_code=404,
            detail=f"规则版本 {version} 不存在"
        )

    doc = _rules_storage[version]

    return CaliberRuleDetailResponse(
        document_id=doc.document_id,
        document_name=doc.document_name,
        publisher=doc.publisher,
        publish_date=doc.publish_date,
        version=version,
        rules=doc.rules,
    )


@router.delete(
    "/rules/{version}",
    response_model=DeleteRuleResponse,
    responses={
        404: {"model": ErrorResponse, "description": "规则版本不存在"},
    },
)
async def delete_caliber_rules(version: str):
    """
    删除指定版本的规则

    从存储中删除指定版本的规则。删除操作不可恢复。

    路径参数:
        version: 规则版本号

    返回:
        success: 删除是否成功
        message: 操作信息
        deleted_version: 被删除的版本号
    """
    if version not in _rules_storage:
        raise HTTPException(
            status_code=404,
            detail=f"规则版本 {version} 不存在"
        )

    del _rules_storage[version]

    return DeleteRuleResponse(
        success=True,
        message=f"规则版本 {version} 已删除",
        deleted_version=version,
    )


def get_rules_storage() -> dict[str, CaliberRulesDocument]:
    """获取规则存储（供其他模块使用）"""
    return _rules_storage


def reload_rules_from_storage(parser: CaliberParser) -> None:
    """从存储重新加载规则到解析器"""
    for version, doc in _rules_storage.items():
        try:
            parser.load_rules_from_dict(doc.model_dump(mode="json"))
        except CaliberParseError:
            pass  # 忽略加载错误
