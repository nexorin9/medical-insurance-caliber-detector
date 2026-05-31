"""
医保口径偏差 - HTML 对账说明生成器
使用 Jinja2 模板生成可读 HTML 报告
"""

import os
from datetime import datetime
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.comparison_engine.detector import Deviation, RecordDeviationResult


class HtmlReportGenerator:
    """HTML 对账说明生成器"""

    def __init__(self, template_dir: Optional[str] = None):
        """
        初始化 HTML 报告生成器

        Args:
            template_dir: 模板目录路径（可选，默认使用项目 templates 目录）
        """
        if template_dir is None:
            # 默认使用项目根目录下的 templates 目录
            template_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "templates"
            )

        self._template_dir = template_dir
        self._env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(['html', 'xml'])
        )

    def generate_html_report(
        self,
        record_results: list[RecordDeviationResult],
        batch_id: str,
        timestamp: str,
        operator: Optional[str] = None,
        template_name: str = "deviation_report.html.j2"
    ) -> str:
        """
        生成 HTML 格式对账说明报告

        Args:
            record_results: 记录偏差结果列表
            batch_id: 批次ID
            timestamp: 时间戳
            operator: 操作员（可选）
            template_name: 模板文件名

        Returns:
            HTML 字符串
        """
        # 提取所有偏差
        deviations = []
        for result in record_results:
            for deviation in result.deviations:
                dev_dict = {
                    "field_name": deviation.field_name,
                    "deviation_type": self._format_deviation_type(deviation.deviation_type.value),
                    "expected_value": str(deviation.expected_value),
                    "actual_value": str(deviation.actual_value),
                    "details": deviation.details,
                    "severity": deviation.severity,
                    "suggestion": deviation.suggestion
                }
                deviations.append(dev_dict)

        # 计算汇总统计
        total_records = len(record_results)
        total_deviations = len(deviations)
        non_compliant_count = sum(1 for r in record_results if not r.is_compliant)
        compliant_count = total_records - non_compliant_count
        compliance_rate = compliant_count / total_records if total_records > 0 else 0.0

        summary = {
            "total_records": total_records,
            "total_deviations": total_deviations,
            "compliant_count": compliant_count,
            "non_compliant_count": non_compliant_count,
            "compliance_rate": compliance_rate
        }

        # 加载并渲染模板
        template = self._env.get_template(template_name)

        html = template.render(
            batch_id=batch_id,
            timestamp=timestamp,
            operator=operator,
            summary=summary,
            deviations=deviations
        )

        return html

    def generate_html_report_to_file(
        self,
        record_results: list[RecordDeviationResult],
        batch_id: str,
        timestamp: str,
        output_path: str,
        operator: Optional[str] = None,
        template_name: str = "deviation_report.html.j2"
    ) -> None:
        """
        生成 HTML 报告并写入文件

        Args:
            record_results: 记录偏差结果列表
            batch_id: 批次ID
            timestamp: 时间戳
            output_path: 输出文件路径
            operator: 操作员（可选）
            template_name: 模板文件名
        """
        html = self.generate_html_report(
            record_results, batch_id, timestamp, operator, template_name
        )

        # 确保输出目录存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

    def _format_deviation_type(self, dev_type: str) -> str:
        """格式化偏差类型显示名称"""
        type_mapping = {
            "domain_violation": "定义域超限",
            "formula_mismatch": "计算公式差异",
            "missing_value": "缺失值",
            "caliber_version_diff": "口径版本差",
            "mapping_missing": "映射缺失",
            "type_mismatch": "类型不匹配"
        }
        return type_mapping.get(dev_type, dev_type)

    def generate_html_report_from_dict(
        self,
        batch_id: str,
        timestamp: str,
        operator: str,
        deviation_summary: dict,
        deviation_table: list[dict],
        template_name: str = "deviation_report.html.j2"
    ) -> str:
        """
        从预格式化字典数据生成 HTML 报告

        Args:
            batch_id: 批次ID
            timestamp: 时间戳
            operator: 操作员
            deviation_summary: 偏差汇总 dict（包含 total_records, total_deviations 等）
            deviation_table: 偏差明细列表，每项包含 field_name, deviation_type, his_value, standard_value, deviation_description, suggestion
            template_name: 模板文件名

        Returns:
            HTML 字符串
        """
        # 计算合规率
        total_records = deviation_summary.get("total_records", 0)
        total_deviations = deviation_summary.get("total_deviations", 0)
        compliant_count = deviation_summary.get("compliant_count", 0)
        non_compliant_count = deviation_summary.get("non_compliant_count", 0)
        compliance_rate = compliant_count / total_records if total_records > 0 else 0.0

        summary = {
            "total_records": total_records,
            "total_deviations": total_deviations,
            "compliant_count": compliant_count,
            "non_compliant_count": non_compliant_count,
            "compliance_rate": compliance_rate
        }

        # 格式化偏差类型
        deviations = []
        for item in deviation_table:
            deviations.append({
                "field_name": item.get("field_name", ""),
                "deviation_type": self._format_deviation_type(item.get("deviation_type", "")),
                "expected_value": item.get("standard_value", ""),
                "actual_value": item.get("his_value", ""),
                "details": item.get("deviation_description", ""),
                "severity": 0,
                "suggestion": item.get("suggestion", "")
            })

        # 加载并渲染模板
        template = self._env.get_template(template_name)

        html = template.render(
            batch_id=batch_id,
            timestamp=timestamp,
            operator=operator,
            summary=summary,
            deviations=deviations
        )

        return html