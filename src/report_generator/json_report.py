"""
医保口径偏差 - JSON 差异清单生成器
将比对结果输出为结构化 JSON 报告
"""

import json
from dataclasses import dataclass, asdict
from typing import Any, Optional

from src.comparison_engine.detector import Deviation, RecordDeviationResult
from src.comparison_engine.classifier import ClassificationResult, ClassificationType


@dataclass
class DeviationListItem:
    """偏差清单单项"""
    field_name: str
    deviation_type: str
    expected_value: Any
    actual_value: Any
    severity: int
    suggestion: str

    def to_dict(self) -> dict:
        return {
            "field_name": self.field_name,
            "deviation_type": self.deviation_type,
            "expected_value": self.expected_value,
            "actual_value": self.actual_value,
            "severity": self.severity,
            "suggestion": self.suggestion
        }


@dataclass
class JsonReportSummary:
    """JSON 报告摘要"""
    total_records: int
    total_deviations: int
    compliant_count: int
    non_compliant_count: int
    compliance_rate: float

    def to_dict(self) -> dict:
        return asdict(self)


class JsonReportGenerator:
    """JSON 差异清单生成器"""

    def generate_json_report(
        self,
        record_results: list[RecordDeviationResult],
        batch_id: str,
        timestamp: str,
        include_classifications: bool = False
    ) -> dict:
        """
        生成 JSON 格式偏差报告

        Args:
            record_results: 记录偏差结果列表
            batch_id: 批次ID
            timestamp: 时间戳
            include_classifications: 是否包含分类信息

        Returns:
            结构化 JSON 报告字典
        """
        deviation_list = []
        total_deviations = 0
        non_compliant_count = 0

        for result in record_results:
            for deviation in result.deviations:
                item = DeviationListItem(
                    field_name=deviation.field_name,
                    deviation_type=deviation.deviation_type.value,
                    expected_value=deviation.expected_value,
                    actual_value=deviation.actual_value,
                    severity=deviation.severity,
                    suggestion=deviation.suggestion
                )
                deviation_list.append(item.to_dict())
                total_deviations += 1

            if not result.is_compliant:
                non_compliant_count += 1

        total_records = len(record_results)
        compliant_count = total_records - non_compliant_count
        compliance_rate = compliant_count / total_records if total_records > 0 else 0.0

        report = {
            "batch_id": batch_id,
            "timestamp": timestamp,
            "deviation_count": total_deviations,
            "deviation_list": deviation_list,
            "summary": {
                "total_records": total_records,
                "total_deviations": total_deviations,
                "compliant_count": compliant_count,
                "non_compliant_count": non_compliant_count,
                "compliance_rate": round(compliance_rate, 4)
            }
        }

        return report

    def generate_json_report_with_classifications(
        self,
        record_results: list[RecordDeviationResult],
        classification_results: list[ClassificationResult],
        batch_id: str,
        timestamp: str
    ) -> dict:
        """
        生成包含偏差分类信息的 JSON 报告

        Args:
            record_results: 记录偏差结果列表
            classification_results: 分类结果列表
            batch_id: 批次ID
            timestamp: 时间戳

        Returns:
            结构化 JSON 报告字典（包含 classification 字段）
        """
        deviation_list = []
        classification_map = {
            (cr.original_deviation.field_name, cr.original_deviation.deviation_type.value): cr
            for cr in classification_results
        }

        for result in record_results:
            for deviation in result.deviations:
                key = (deviation.field_name, deviation.deviation_type.value)
                classification = classification_map.get(key)

                item = {
                    "field_name": deviation.field_name,
                    "deviation_type": deviation.deviation_type.value,
                    "expected_value": deviation.expected_value,
                    "actual_value": deviation.actual_value,
                    "severity": deviation.severity,
                    "suggestion": deviation.suggestion
                }

                if classification:
                    item["classification"] = classification.classification.value
                    item["classification_confidence"] = classification.confidence
                    item["classification_reason"] = classification.reason

                deviation_list.append(item)

        total_records = len(record_results)
        total_deviations = len(deviation_list)
        non_compliant_count = sum(1 for r in record_results if not r.is_compliant)
        compliant_count = total_records - non_compliant_count
        compliance_rate = compliant_count / total_records if total_records > 0 else 0.0

        return {
            "batch_id": batch_id,
            "timestamp": timestamp,
            "deviation_count": total_deviations,
            "deviation_list": deviation_list,
            "summary": {
                "total_records": total_records,
                "total_deviations": total_deviations,
                "compliant_count": compliant_count,
                "non_compliant_count": non_compliant_count,
                "compliance_rate": round(compliance_rate, 4)
            }
        }

    def export_to_file(self, report: dict, output_path: str) -> None:
        """
        将 JSON 报告导出到文件

        Args:
            report: 报告字典
            output_path: 输出文件路径
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    def to_json_string(self, report: dict) -> str:
        """
        将报告转换为 JSON 字符串

        Args:
            report: 报告字典

        Returns:
            JSON 字符串
        """
        return json.dumps(report, ensure_ascii=False, indent=2)