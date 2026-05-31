"""
比对执行引擎 REST API 路由
批量比对接口
"""

from typing import Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from src.caliber_parser.parser import CaliberParser
from src.caliber_parser.schema import CaliberRulesDocument
from src.field_mapper.models import FieldMappingConfig
from src.field_mapper.mapper import FieldMapper
from src.field_mapper.loader import FieldMappingYAMLLoader
from src.comparison_engine.detector import DeviationDetector, RecordDeviationResult
from src.comparison_engine.classifier import DeviationClassifier, ClassificationResult
from src.comparison_engine.aggregator import DeviationAggregator
from src.comparison_engine.fallback import FallbackHandler
from src.db.comparison_result import ComparisonResultStore


router = APIRouter(prefix="/api/v1", tags=["比对执行"])


class ComparisonEngine:
    """比对执行引擎（内存实例）"""

    def __init__(self):
        self._parser = CaliberParser()
        self._mapper: Optional[FieldMapper] = None
        self._classifier = DeviationClassifier()
        self._aggregator = DeviationAggregator()
        self._fallback_handler = FallbackHandler()
        self._result_store = ComparisonResultStore()
        self._caliber_doc: Optional[CaliberRulesDocument] = None
        self._detector = DeviationDetector(self._parser, self._mapper, self._classifier)

    def load_caliber_rules(self, rules_path: str) -> bool:
        """加载口径规则"""
        try:
            self._caliber_doc = self._parser.load_rules(rules_path)
            self._detector = DeviationDetector(self._parser, self._mapper, self._classifier)
            self._detector.load_caliber_document(self._caliber_doc)
            return True
        except Exception:
            return False

    def load_field_mapping(self, mapping_path: str) -> bool:
        """加载字段映射"""
        try:
            loader = FieldMappingYAMLLoader()
            loader.load_mapping(mapping_path)
            table = loader.get_active_mapping("HIS_SETTLEMENT")
            if table:
                self._mapper = FieldMapper(table)
                self._detector = DeviationDetector(self._parser, self._mapper, self._classifier)
                if self._caliber_doc:
                    self._detector.load_caliber_document(self._caliber_doc)
                return True
            return False
        except Exception:
            return False

    def compare_single(
        self,
        record: dict,
        record_id: str,
        operator: str = "system"
    ) -> dict:
        """单笔比对"""
        # 检测偏差
        record_result = self._detector.detect_record_deviation(record, record_id)

        # 分类偏差
        classified = []
        for deviation in record_result.deviations:
            classification = self._classifier.classify_deviation(deviation)
            classified.append(classification)

        # 聚合
        self._aggregator.add_classification_results(classified, record_id)

        # 存储结果
        batch_id = f"SINGLE_{record_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        self._result_store.store_comparison_result(
            batch_id=batch_id,
            operator=operator,
            his_version="HIS_SIMULATED",
            caliber_version=self._parser.get_all_versions()[0] if self._parser.get_all_versions() else "2024.1",
            deviation_count=len(record_result.deviations),
            deviation_detail=[c.to_dict() for c in classified]
        )

        return {
            "batch_id": batch_id,
            "record_id": record_id,
            "deviation_count": len(record_result.deviations),
            "is_compliant": record_result.is_compliant,
            "deviations": [c.to_dict() for c in classified]
        }

    def compare_batch(
        self,
        records: list,
        operator: str = "system"
    ) -> dict:
        """批量比对"""
        if len(records) > 1000:
            raise ValueError("批量比对最多支持1000条记录")

        results = []
        batch_id = f"BATCH_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        for i, record in enumerate(records):
            record_id = record.get("record_id", f"RECORD_{i+1}")
            # 检测偏差
            record_result = self._detector.detect_record_deviation(record, record_id)
            # 分类偏差
            classified = []
            for deviation in record_result.deviations:
                classification = self._classifier.classify_deviation(deviation)
                classified.append(classification)
            # 聚合
            self._aggregator.add_classification_results(classified, record_id)
            results.append({
                "record_id": record_id,
                "deviation_count": len(record_result.deviations),
                "is_compliant": record_result.is_compliant
            })

        # 存储结果
        total_deviations = sum(r["deviation_count"] for r in results)
        self._result_store.store_comparison_result(
            batch_id=batch_id,
            operator=operator,
            his_version="HIS_SIMULATED",
            caliber_version=self._parser.get_all_versions()[0] if self._parser.get_all_versions() else "2024.1",
            deviation_count=total_deviations,
            deviation_detail=results
        )

        return {
            "batch_id": batch_id,
            "total_records": len(records),
            "deviation_count": total_deviations,
            "results": results
        }

    def get_comparison_result(self, batch_id: str) -> Optional[dict]:
        """获取比对结果"""
        return self._result_store.get_result_by_batch_id(batch_id)

    def get_deviations(self, batch_id: str) -> list:
        """获取偏差明细"""
        result = self._result_store.get_result_by_batch_id(batch_id)
        if result:
            return result.get("deviation_detail", [])
        return []

    def get_summary(self, batch_id: str) -> dict:
        """获取聚合摘要"""
        result = self._result_store.get_result_by_batch_id(batch_id)
        if not result:
            return {}
        return self._aggregator.get_full_aggregation().to_dict()


# 全局比对引擎实例
_engine = ComparisonEngine()


@router.post("/compare")
async def compare_single(
    record: dict,
    operator: str = "system"
):
    """
    单笔结算数据比对

    Args:
        record: HIS结算数据记录
        operator: 操作员

    Returns:
        比对结果与偏差报告
    """
    try:
        record_id = record.get("record_id", f"SINGLE_{datetime.now().strftime('%Y%m%d%H%M%S')}")
        result = _engine.compare_single(record, record_id, operator)
        return JSONResponse(content=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"比对失败: {e}")


@router.post("/batch")
async def compare_batch(
    records: list,
    operator: str = "system"
):
    """
    批量结算数据比对

    Args:
        records: HIS结算数据列表（最多1000条）
        operator: 操作员

    Returns:
        批量比对结果
    """
    if len(records) > 1000:
        raise HTTPException(status_code=400, detail="批量比对最多支持1000条记录")

    try:
        result = _engine.compare_batch(records, operator)
        return JSONResponse(content=result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量比对失败: {e}")


@router.get("/comparison/{batch_id}")
async def get_comparison_result(batch_id: str):
    """
    查询比对结果

    Args:
        batch_id: 批次ID

    Returns:
        比对结果详情
    """
    result = _engine.get_comparison_result(batch_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"批次 {batch_id} 不存在")
    return JSONResponse(content=result)


@router.get("/comparison/{batch_id}/deviations")
async def get_deviations(batch_id: str):
    """
    获取偏差明细

    Args:
        batch_id: 批次ID

    Returns:
        偏差明细列表
    """
    deviations = _engine.get_deviations(batch_id)
    return {"batch_id": batch_id, "deviations": deviations}


@router.get("/comparison/{batch_id}/summary")
async def get_summary(batch_id: str):
    """
    获取聚合摘要

    Args:
        batch_id: 批次ID

    Returns:
        聚合统计摘要
    """
    summary = _engine.get_summary(batch_id)
    if not summary:
        raise HTTPException(status_code=404, detail=f"批次 {batch_id} 不存在")
    return JSONResponse(content=summary)


def init_comparison_engine(rules_path: Optional[str] = None, mapping_path: Optional[str] = None):
    """初始化比对引擎（可选的启动函数）"""
    if rules_path:
        _engine.load_caliber_rules(rules_path)
    if mapping_path:
        _engine.load_field_mapping(mapping_path)