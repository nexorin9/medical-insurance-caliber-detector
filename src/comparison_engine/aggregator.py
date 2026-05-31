"""
医保口径偏差聚合器
对批量结算数据进行聚合分析，统计偏差分布
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
from collections import defaultdict

from src.comparison_engine.detector import Deviation, RecordDeviationResult
from src.comparison_engine.classifier import ClassificationResult, ClassificationType


@dataclass
class FieldDeviationStats:
    """字段偏差统计"""
    field_name: str
    deviation_count: int = 0
    deviation_types: dict[str, int] = field(default_factory=dict)
    severity_scores: list[int] = field(default_factory=list)
    avg_severity: float = 0.0
    max_severity: int = 0
    records: list[str] = field(default_factory=list)  # record_ids

    def add_deviation(self, deviation: Deviation, record_id: str):
        self.deviation_count += 1
        self.severity_scores.append(deviation.severity)
        dt = deviation.deviation_type.value
        self.deviation_types[dt] = self.deviation_types.get(dt, 0) + 1
        if deviation.severity > self.max_severity:
            self.max_severity = deviation.severity
        if record_id not in self.records:
            self.records.append(record_id)

    def calculate_avg_severity(self):
        if self.severity_scores:
            self.avg_severity = sum(self.severity_scores) / len(self.severity_scores)

    def to_dict(self) -> dict:
        self.calculate_avg_severity()
        return {
            "field_name": self.field_name,
            "deviation_count": self.deviation_count,
            "affected_records": len(self.records),
            "deviation_types": self.deviation_types,
            "avg_severity": round(self.avg_severity, 2),
            "max_severity": self.max_severity,
        }


@dataclass
class TypeDeviationStats:
    """类型偏差统计"""
    deviation_type: str
    count: int = 0
    fields: list[str] = field(default_factory=list)
    records: list[str] = field(default_factory=list)
    total_severity: int = 0
    avg_severity: float = 0.0

    def add_deviation(self, deviation: Deviation, record_id: str, field_name: str):
        self.count += 1
        self.total_severity += deviation.severity
        if record_id not in self.records:
            self.records.append(record_id)
        if field_name not in self.fields:
            self.fields.append(field_name)

    def calculate_avg_severity(self):
        if self.count > 0:
            self.avg_severity = self.total_severity / self.count

    def to_dict(self) -> dict:
        self.calculate_avg_severity()
        return {
            "deviation_type": self.deviation_type,
            "count": self.count,
            "affected_fields": len(self.fields),
            "affected_records": len(self.records),
            "avg_severity": round(self.avg_severity, 2),
        }


@dataclass
class DeptDeviationStats:
    """科室偏差统计"""
    dept_name: str
    deviation_count: int = 0
    records: list[str] = field(default_factory=list)
    field_deviations: dict[str, int] = field(default_factory=dict)

    def add_deviation(self, deviation: Deviation, record_id: str):
        self.deviation_count += 1
        if record_id not in self.records:
            self.records.append(record_id)
        field_name = deviation.field_name
        self.field_deviations[field_name] = self.field_deviations.get(field_name, 0) + 1

    def to_dict(self) -> dict:
        return {
            "dept_name": self.dept_name,
            "deviation_count": self.deviation_count,
            "affected_records": len(self.records),
            "field_deviations": self.field_deviations,
        }


@dataclass
class TimeDeviationStats:
    """时间段偏差统计"""
    period: str  # YYYY-MM 或 YYYY-Q
    deviation_count: int = 0
    records: list[str] = field(default_factory=list)
    type_breakdown: dict[str, int] = field(default_factory=dict)

    def add_deviation(self, deviation: Deviation, record_id: str, timestamp: str):
        self.deviation_count += 1
        if record_id not in self.records:
            self.records.append(record_id)
        dt = deviation.deviation_type.value
        self.type_breakdown[dt] = self.type_breakdown.get(dt, 0) + 1

    def to_dict(self) -> dict:
        return {
            "period": self.period,
            "deviation_count": self.deviation_count,
            "affected_records": len(self.records),
            "type_breakdown": self.type_breakdown,
        }


@dataclass
class AggregationResult:
    """聚合结果"""
    total_records: int = 0
    total_deviations: int = 0
    compliant_count: int = 0
    non_compliant_count: int = 0
    compliance_rate: float = 0.0
    by_field: dict[str, dict] = field(default_factory=dict)
    by_type: dict[str, dict] = field(default_factory=dict)
    by_dept: dict[str, dict] = field(default_factory=dict)
    by_time: dict[str, dict] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "summary": {
                "total_records": self.total_records,
                "total_deviations": self.total_deviations,
                "compliant_count": self.compliant_count,
                "non_compliant_count": self.non_compliant_count,
                "compliance_rate": round(self.compliance_rate, 4),
            },
            "by_field": self.by_field,
            "by_type": self.by_type,
            "by_dept": self.by_dept,
            "by_time": self.by_time,
        }


class DeviationAggregator:
    """偏差聚合器"""

    def __init__(self):
        self._field_stats: dict[str, FieldDeviationStats] = defaultdict(
            lambda: FieldDeviationStats(field_name="")
        )
        self._type_stats: dict[str, TypeDeviationStats] = {}
        self._dept_stats: dict[str, DeptDeviationStats] = {}
        self._time_stats: dict[str, TimeDeviationStats] = {}
        self._record_results: list[RecordDeviationResult] = []

    def add_record_result(self, result: RecordDeviationResult, timestamp: Optional[str] = None):
        """添加单条记录偏差结果"""
        self._record_results.append(result)

        # 提取时间周期
        period = self._extract_period(timestamp)
        if period not in self._time_stats:
            self._time_stats[period] = TimeDeviationStats(period=period)

        # 提取科室（从 record_id 尝试提取，或使用默认）
        dept = self._extract_dept(result.record_id)

        for deviation in result.deviations:
            # 按字段聚合
            field_name = deviation.field_name
            if field_name not in self._field_stats:
                self._field_stats[field_name] = FieldDeviationStats(field_name=field_name)
            self._field_stats[field_name].add_deviation(deviation, result.record_id)

            # 按类型聚合
            dt = deviation.deviation_type.value
            if dt not in self._type_stats:
                self._type_stats[dt] = TypeDeviationStats(deviation_type=dt)
            self._type_stats[dt].add_deviation(deviation, result.record_id, field_name)

            # 按科室聚合
            if dept not in self._dept_stats:
                self._dept_stats[dept] = DeptDeviationStats(dept_name=dept)
            self._dept_stats[dept].add_deviation(deviation, result.record_id)

            # 按时间聚合
            self._time_stats[period].add_deviation(deviation, result.record_id, timestamp)

    def add_classification_results(
        self,
        results: list[ClassificationResult],
        record_id: Optional[str] = None,
        timestamp: Optional[str] = None
    ):
        """从分类结果批量添加"""
        record_id = record_id or "unknown"
        period = self._extract_period(timestamp)

        if period not in self._time_stats:
            self._time_stats[period] = TimeDeviationStats(period=period)

        dept = self._extract_dept(record_id)

        for cr in results:
            deviation = cr.original_deviation
            field_name = deviation.field_name

            # 按字段聚合
            if field_name not in self._field_stats:
                self._field_stats[field_name] = FieldDeviationStats(field_name=field_name)
            self._field_stats[field_name].add_deviation(deviation, record_id)

            # 按类型聚合
            dt = cr.classification.value
            if dt not in self._type_stats:
                self._type_stats[dt] = TypeDeviationStats(deviation_type=dt)
            self._type_stats[dt].add_deviation(deviation, record_id, field_name)

            # 按科室聚合
            if dept not in self._dept_stats:
                self._dept_stats[dept] = DeptDeviationStats(dept_name=dept)
            self._dept_stats[dept].add_deviation(deviation, record_id)

            # 按时间聚合
            self._time_stats[period].add_deviation(deviation, record_id, timestamp)

    def aggregate_by_field(self) -> dict[str, dict]:
        """
        按字段聚合偏差

        Returns:
            字段偏差统计字典 {field_name: stats}
        """
        result = {}
        for field_name, stats in sorted(
            self._field_stats.items(),
            key=lambda x: x[1].deviation_count,
            reverse=True
        ):
            stats.calculate_avg_severity()
            result[field_name] = stats.to_dict()
        return result

    def aggregate_by_type(self) -> dict[str, dict]:
        """
        按偏差类型聚合

        Returns:
            类型偏差统计字典 {deviation_type: stats}
        """
        result = {}
        for dt, stats in sorted(
            self._type_stats.items(),
            key=lambda x: x[1].count,
            reverse=True
        ):
            stats.calculate_avg_severity()
            result[dt] = stats.to_dict()
        return result

    def aggregate_by_dept(self) -> dict[str, dict]:
        """
        按科室聚合偏差

        Returns:
            科室偏差统计字典 {dept_name: stats}
        """
        result = {}
        for dept, stats in sorted(
            self._dept_stats.items(),
            key=lambda x: x[1].deviation_count,
            reverse=True
        ):
            result[dept] = stats.to_dict()
        return result

    def aggregate_by_time(self, granularity: str = "month") -> dict[str, dict]:
        """
        按时间段聚合偏差

        Args:
            granularity: 时间粒度 "month" 或 "quarter"

        Returns:
            时间段偏差统计字典 {period: stats}
        """
        if granularity == "quarter":
            # 转换为季度
            time_stats_by_quarter = {}
            for period, stats in self._time_stats.items():
                year, month = period.split("-")
                quarter = f"{year}-Q{(int(month) - 1) // 3 + 1}"
                if quarter not in time_stats_by_quarter:
                    time_stats_by_quarter[quarter] = TimeDeviationStats(period=quarter)
                time_stats_by_quarter[quarter].deviation_count += stats.deviation_count
                for rec in stats.records:
                    if rec not in time_stats_by_quarter[quarter].records:
                        time_stats_by_quarter[quarter].records.append(rec)
                for dt, cnt in stats.type_breakdown.items():
                    time_stats_by_quarter[quarter].type_breakdown[dt] = (
                        time_stats_by_quarter[quarter].type_breakdown.get(dt, 0) + cnt
                    )
            result = {}
            for p, s in sorted(time_stats_by_quarter.items()):
                result[p] = s.to_dict()
            return result
        else:
            result = {}
            for period, stats in sorted(self._time_stats.items()):
                result[period] = stats.to_dict()
            return result

    def get_full_aggregation(self) -> AggregationResult:
        """
        获取完整聚合结果

        Returns:
            完整聚合结果
        """
        total_records = len(self._record_results) or len(set(
            r for stats in [self._field_stats, self._type_stats]
            for s in stats.values()
            for r in (getattr(s, 'records', []) or [])
        ))
        total_deviations = sum(s.deviation_count for s in self._field_stats.values())
        compliant_count = sum(1 for r in self._record_results if r.is_compliant)
        non_compliant_count = len(self._record_results) - compliant_count

        result = AggregationResult(
            total_records=total_records,
            total_deviations=total_deviations,
            compliant_count=compliant_count,
            non_compliant_count=non_compliant_count,
            compliance_rate=compliant_count / total_records if total_records > 0 else 0.0,
            by_field=self.aggregate_by_field(),
            by_type=self.aggregate_by_type(),
            by_dept=self.aggregate_by_dept(),
            by_time=self.aggregate_by_time(),
        )
        return result

    def _extract_period(self, timestamp: Optional[str]) -> str:
        """从时间戳提取期间（YYYY-MM）"""
        if timestamp:
            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                return dt.strftime("%Y-%m")
            except (ValueError, AttributeError):
                pass
        return datetime.now().strftime("%Y-%m")

    def _extract_dept(self, record_id: str) -> str:
        """从记录ID提取科室信息"""
        # 尝试从 record_id 中提取科室编码
        # 格式假设: DEPT_CODE_RECORD_ID 或类似
        if "_" in record_id:
            parts = record_id.split("_")
            if len(parts) >= 2:
                return parts[0]
        return "UNKNOWN"