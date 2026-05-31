"""
比对执行引擎模块
包含偏差检测器、分类器、聚合器、边界处理与降级策略
"""

from src.comparison_engine.detector import (
    Deviation,
    DeviationType,
    DeviationDetector,
    RecordDeviationResult,
    SeverityLevel,
)

__all__ = [
    "Deviation",
    "DeviationType",
    "DeviationDetector",
    "RecordDeviationResult",
    "SeverityLevel",
]