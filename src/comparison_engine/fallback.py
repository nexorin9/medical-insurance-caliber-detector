"""
医保口径偏差检测器 - 边界处理与降级策略
当口径文档无法解析、HIS字段无映射、差异值边界模糊时提供降级处理
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import logging

from src.comparison_engine.detector import Deviation, DeviationType, SeverityLevel


class DegradationReason(str, Enum):
    """降级原因枚举"""
    UNPARSEABLE_CALIBER = "unparseable_caliber"           # 口径文档无法解析
    UNMAPPED_FIELD = "unmapped_field"                   # HIS字段无映射
    AMBIGUOUS_DEVIATION = "ambiguous_deviation"         # 差异值边界模糊
    MISSING_CALIBER_VERSION = "missing_caliber_version" # 缺少口径版本


@dataclass
class DegradationEvent:
    """降级事件记录"""
    timestamp: str
    reason: DegradationReason
    field_name: str
    details: str
    suggested_action: str
    original_value: Any = None

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "reason": self.reason.value,
            "field_name": self.field_name,
            "details": self.details,
            "suggested_action": self.suggested_action,
            "original_value": self.original_value
        }


@dataclass
class FallbackResult:
    """降级处理结果"""
    deviation: Optional[Deviation]
    degraded: bool
    degradation_event: Optional[DegradationEvent] = None

    def to_dict(self) -> dict:
        return {
            "deviation": self.deviation.to_dict() if self.deviation else None,
            "degraded": self.degraded,
            "degradation_event": self.degradation_event.to_dict() if self.degradation_event else None
        }


class FallbackHandler:
    """边界处理与降级策略处理器"""

    def __init__(self):
        self._degradation_log: list[DegradationEvent] = []
        self._logger = logging.getLogger(__name__)

    def handle_unparseable_caliber(
        self,
        field_name: str,
        raw_caliber_content: Any,
        parser_error: str
    ) -> FallbackResult:
        """
        处理口径文档无法解析的情况

        Args:
            field_name: 字段名
            raw_caliber_content: 原始口径内容
            parser_error: 解析错误信息

        Returns:
            降级处理结果
        """
        timestamp = datetime.now().isoformat()

        event = DegradationEvent(
            timestamp=timestamp,
            reason=DegradationReason.UNPARSEABLE_CALIBER,
            field_name=field_name,
            details=f"口径规则解析失败: {parser_error}",
            suggested_action="请检查口径规则格式是否符合规范，或联系信息科配置正确的口径规则",
            original_value=raw_caliber_content
        )
        self._degradation_log.append(event)
        self._logger.warning(f"口径文档无法解析 [{field_name}]: {parser_error}")

        # 跳过该字段，生成标注偏差
        deviation = Deviation(
            field_name=field_name,
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value="口径规则有效",
            actual_value="[解析失败]",
            severity=SeverityLevel.WARNING,
            suggestion="口径规则无法解析，请联系信息科检查口径规则配置",
            details=f"解析错误: {parser_error}"
        )

        return FallbackResult(
            deviation=deviation,
            degraded=True,
            degradation_event=event
        )

    def handle_unmapped_field(
        self,
        his_field_name: str,
        mapped_caliber_fields: list[str]
    ) -> FallbackResult:
        """
        处理 HIS 字段无映射的情况

        Args:
            his_field_name: HIS 原始字段名
            mapped_caliber_fields: 已映射的标准口径字段列表

        Returns:
            降级处理结果
        """
        timestamp = datetime.now().isoformat()

        event = DegradationEvent(
            timestamp=timestamp,
            reason=DegradationReason.UNMAPPED_FIELD,
            field_name=his_field_name,
            details=f"HIS字段 '{his_field_name}' 在当前映射表中无对应口径字段",
            suggested_action="请在字段映射配置中添加 HIS 字段到标准口径字段的映射关系",
            original_value=None
        )
        self._degradation_log.append(event)
        self._logger.warning(f"HIS字段无映射 [{his_field_name}]: 请检查映射表配置")

        # 生成"映射缺失"偏差
        deviation = Deviation(
            field_name=his_field_name,
            deviation_type=DeviationType.MAPPING_MISSING,
            expected_value="标准口径字段",
            actual_value="[未映射]",
            severity=SeverityLevel.INFO,
            suggestion=f"HIS字段 '{his_field_name}' 需要配置到标准口径字段的映射",
            details=f"当前已映射字段: {mapped_caliber_fields}"
        )

        return FallbackResult(
            deviation=deviation,
            degraded=True,
            degradation_event=event
        )

    def handle_ambiguous_deviation(
        self,
        field_name: str,
        actual_value: Any,
        expected_value: Any,
        boundary_confidence: float
    ) -> FallbackResult:
        """
        处理差异值边界模糊的情况

        Args:
            field_name: 字段名
            actual_value: 实际值
            expected_value: 期望值
            boundary_confidence: 边界置信度 (0-1)

        Returns:
            降级处理结果
        """
        timestamp = datetime.now().isoformat()

        # 置信度越低，越需要人工复核
        needs_review = boundary_confidence < 0.7

        event = DegradationEvent(
            timestamp=timestamp,
            reason=DegradationReason.AMBIGUOUS_DEVIATION,
            field_name=field_name,
            details=f"差异值边界模糊，置信度: {boundary_confidence:.2%}",
            suggested_action="建议人工复核此偏差判定结果" if needs_review else "偏差判定可能存在误差，请关注",
            original_value=actual_value
        )
        self._degradation_log.append(event)
        self._logger.warning(
            f"差异值边界模糊 [{field_name}]: actual={actual_value}, "
            f"expected={expected_value}, confidence={boundary_confidence:.2%}"
        )

        # 标记为"疑似"偏差
        deviation = Deviation(
            field_name=field_name,
            deviation_type=DeviationType.DOMAIN_VIOLATION,
            expected_value=expected_value,
            actual_value=actual_value,
            severity=SeverityLevel.WARNING,
            suggestion="[疑似] 偏差边界模糊，建议人工复核",
            details=f"边界置信度 {boundary_confidence:.2%}，可能需要人工确认"
        )

        return FallbackResult(
            deviation=deviation,
            degraded=True,
            degradation_event=event
        )

    def handle_missing_caliber_version(
        self,
        field_name: str,
        available_versions: list[str],
        used_version: str
    ) -> FallbackResult:
        """
        处理缺少口径版本的情况

        Args:
            field_name: 字段名
            available_versions: 可用的版本列表
            used_version: 最终使用的版本

        Returns:
            降级处理结果
        """
        timestamp = datetime.now().isoformat()

        event = DegradationEvent(
            timestamp=timestamp,
            reason=DegradationReason.MISSING_CALIBER_VERSION,
            field_name=field_name,
            details=f"请求的口径版本不存在，使用最新版本 {used_version} 代替",
            suggested_action="请确认所用口径版本是否正确，或更新口径规则配置",
            original_value=None
        )
        self._degradation_log.append(event)
        self._logger.warning(
            f"缺少口径版本 [{field_name}]: 可用版本 {available_versions}, "
            f"使用版本 {used_version}"
        )

        # 生成信息级偏差（版本差异提示）
        deviation = Deviation(
            field_name=field_name,
            deviation_type=DeviationType.CALIBER_VERSION_DIFF,
            expected_value=f"请求版本",
            actual_value=f"[使用版本: {used_version}]",
            severity=SeverityLevel.INFO,
            suggestion=f"使用最新口径版本 {used_version} 进行检测，请确认版本是否正确",
            details=f"可用版本: {available_versions}"
        )

        return FallbackResult(
            deviation=deviation,
            degraded=True,
            degradation_event=event
        )

    def get_degradation_log(self) -> list[dict]:
        """
        获取降级事件日志

        Returns:
            降级事件列表（字典形式）
        """
        return [event.to_dict() for event in self._degradation_log]

    def get_degradation_summary(self) -> dict:
        """
        获取降级事件汇总统计

        Returns:
            降级汇总统计
        """
        summary: dict[str, int] = {}
        for event in self._degradation_log:
            reason = event.reason.value
            summary[reason] = summary.get(reason, 0) + 1
        return summary

    def clear_log(self):
        """清空调式日志"""
        self._degradation_log.clear()