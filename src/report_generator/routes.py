"""
报告生成器 REST API 路由
报告下载接口
"""

from typing import Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse, Response

from src.report_generator.json_report import JsonReportGenerator
from src.report_generator.html_report import HtmlReportGenerator
from src.report_generator.appeal_draft import AppealDraftGenerator
from src.comparison_engine.routes import _engine


router = APIRouter(prefix="/api/v1/report", tags=["报告管理"])


@router.get("/{batch_id}")
async def get_report_list(batch_id: str):
    """
    返回报告列表

    Args:
        batch_id: 批次ID

    Returns:
        可用报告类型列表
    """
    # 检查比对结果是否存在
    result = _engine.get_comparison_result(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"批次 {batch_id} 不存在")

    return {
        "batch_id": batch_id,
        "available_reports": ["json", "html", "appeal"],
        "timestamp": result.get("timestamp", "")
    }


@router.get("/{batch_id}/json")
async def download_json_report(batch_id: str):
    """
    下载 JSON 报告

    Args:
        batch_id: 批次ID

    Returns:
        JSON 格式偏差报告
    """
    result = _engine.get_comparison_result(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"批次 {batch_id} 不存在")

    # 获取偏差明细
    deviations = _engine.get_deviations(batch_id)

    # 生成 JSON 报告
    json_generator = JsonReportGenerator()
    report = json_generator.generate_json_report(
        record_results=[],  # 用空列表，因为 result 中已经有 deviations
        batch_id=batch_id,
        timestamp=result.get("timestamp", datetime.now().isoformat())
    )

    # 重建 deviation_list 从存储的 deviation_detail
    if "deviation_detail" in result:
        deviation_list = []
        for detail in result["deviation_detail"]:
            if isinstance(detail, dict) and "deviations" in detail:
                # 单条记录结果格式
                for d in detail.get("deviations", []):
                    deviation_list.append(d)
            elif isinstance(detail, dict):
                deviation_list.append(detail)
        report["deviation_list"] = deviation_list
        report["deviation_count"] = len(deviation_list)

    return JSONResponse(content=report)


@router.get("/{batch_id}/html")
async def download_html_report(batch_id: str):
    """
    下载 HTML 对账说明

    Args:
        batch_id: 批次ID

    Returns:
        HTML 格式对账说明
    """
    result = _engine.get_comparison_result(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"批次 {batch_id} 不存在")

    # 获取偏差明细并重建 record_results 格式
    from src.comparison_engine.detector import RecordDeviationResult, Deviation

    deviations_data = _engine.get_deviations(batch_id)

    # 转换偏差数据为 RecordDeviationResult 格式
    record_results = []
    record_result = RecordDeviationResult(
        record_id=batch_id,
        is_compliant=result.get("deviation_count", 0) == 0,
        deviations=[]
    )

    for dev in deviations_data:
        if isinstance(dev, dict):
            dev_type_str = dev.get("deviation_type", "domain_violation")
            severity = dev.get("severity", 5)

            # 转换字典为 Deviation 对象
            deviation = Deviation(
                field_name=dev.get("field_name", ""),
                deviation_type=type('DeviationType', (), {'value': dev_type_str})(),
                expected_value=dev.get("expected_value"),
                actual_value=dev.get("actual_value"),
                details=dev.get("details", ""),
                severity=severity,
                suggestion=dev.get("suggestion", "")
            )
            record_result.deviations.append(deviation)

    if record_result.deviations or True:  # 即使没有偏差也生成报告
        record_results.append(record_result)

    # 生成 HTML 报告
    html_generator = HtmlReportGenerator()
    html_content = html_generator.generate_html_report(
        record_results=record_results,
        batch_id=batch_id,
        timestamp=result.get("timestamp", ""),
        operator=result.get("operator")
    )

    return HTMLResponse(
        content=html_content,
        headers={
            "Content-Disposition": f"attachment; filename=report_{batch_id}.html"
        }
    )


@router.get("/{batch_id}/appeal")
async def download_appeal_draft(batch_id: str):
    """
    下载申诉材料草稿

    Args:
        batch_id: 批次ID

    Returns:
        Markdown 格式申诉材料草稿
    """
    result = _engine.get_comparison_result(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"批次 {batch_id} 不存在")

    # 获取偏差明细
    deviations_data = _engine.get_deviations(batch_id)

    # 重建 RecordDeviationResult 格式
    from src.comparison_engine.detector import RecordDeviationResult, Deviation

    record_results = []
    record_result = RecordDeviationResult(
        record_id=batch_id,
        is_compliant=result.get("deviation_count", 0) == 0,
        deviations=[]
    )

    for dev in deviations_data:
        if isinstance(dev, dict):
            dev_type_str = dev.get("deviation_type", "domain_violation")

            deviation = Deviation(
                field_name=dev.get("field_name", ""),
                deviation_type=type('DeviationType', (), {'value': dev_type_str})(),
                expected_value=dev.get("expected_value"),
                actual_value=dev.get("actual_value"),
                details=dev.get("details", ""),
                severity=dev.get("severity", 5),
                suggestion=dev.get("suggestion", "")
            )
            record_result.deviations.append(deviation)

    if record_result.deviations or True:
        record_results.append(record_result)

    # 生成申诉草稿
    appeal_generator = AppealDraftGenerator()
    appeal_content = appeal_generator.generate_appeal_draft(
        record_results=record_results,
        batch_id=batch_id,
        operator=result.get("operator")
    )

    return Response(
        content=appeal_content,
        media_type="text/markdown",
        headers={
            "Content-Disposition": f"attachment; filename=appeal_{batch_id}.md"
        }
    )