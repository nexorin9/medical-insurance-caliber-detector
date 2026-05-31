"""
批量比对命令 - typer CLI
支持 typer compare his.json caliber_rules.json --output report.html
"""

import typer
import json
import yaml
from pathlib import Path
from typing import Optional

from src.caliber_parser.parser import CaliberParser
from src.caliber_parser.schema import CaliberRulesDocument
from src.field_mapper.loader import FieldMappingLoader
from src.field_mapper.mapper import FieldMapper
from src.comparison_engine.detector import DeviationDetector
from src.comparison_engine.classifier import DeviationClassifier
from src.report_generator.json_report import JsonReportGenerator
from src.report_generator.html_report import HtmlReportGenerator

app = typer.Typer(help="医保口径偏差检测 CLI")


@app.command("compare")
def compare(
    his_json_path: Path = typer.Option(..., help="HIS结算数据JSON文件路径", exists=True),
    caliber_rules_path: Path = typer.Option(..., help="口径规则JSON/YAML文件路径", exists=True),
    field_mapping_path: Optional[Path] = typer.Option(None, help="字段映射YAML文件路径", exists=False),
    output_path: Path = typer.Option(..., help="输出报告路径"),
    format: str = typer.Option("html", help="输出格式: json 或 html"),
    batch_id: Optional[str] = typer.Option(None, help="批次ID，默认为当前时间戳"),
    verbose: bool = typer.Option(False, "--verbose", help="详细输出模式"),
):
    """
    批量比对 HIS 结算数据与口径规则，生成偏差报告
    """
    if not his_json_path.exists():
        typer.echo(f"错误: HIS数据文件不存在: {his_json_path}", err=True)
        raise typer.Exit(1)

    if not caliber_rules_path.exists():
        typer.echo(f"错误: 口径规则文件不存在: {caliber_rules_path}", err=True)
        raise typer.Exit(1)

    if field_mapping_path and not field_mapping_path.exists():
        typer.echo(f"错误: 字段映射文件不存在: {field_mapping_path}", err=True)
        raise typer.Exit(1)

    typer.echo(f"加载 HIS 数据: {his_json_path}")
    with open(his_json_path, 'r', encoding='utf-8') as f:
        his_data = json.load(f)

    # 支持 JSON 或 YAML 格式的口径规则
    typer.echo(f"加载口径规则: {caliber_rules_path}")
    with open(caliber_rules_path, 'r', encoding='utf-8') as f:
        if caliber_rules_path.suffix in ('.yaml', '.yml'):
            caliber_data = yaml.safe_load(f)
        else:
            caliber_data = json.load(f)

    # 解析口径规则
    parser = CaliberParser()
    caliber_doc = parser.parse_document(caliber_data)

    if verbose:
        typer.echo(f"口径规则版本: {caliber_doc.version}")
        typer.echo(f"字段规则数量: {len(caliber_doc.field_rules)}")

    # 初始化映射器
    mapper = None
    if field_mapping_path:
        typer.echo(f"加载字段映射: {field_mapping_path}")
        loader = FieldMappingLoader()
        mapping_config = loader.load(str(field_mapping_path))
        mapper = FieldMapper(mapping_config)

    # 初始化检测器
    detector = DeviationDetector(parser)
    detector.load_caliber_document(caliber_doc)

    classifier = DeviationClassifier()

    # 执行比对
    typer.echo("执行偏差检测...")
    record_results = []

    his_records = his_data.get('records', his_data) if isinstance(his_data, dict) else his_data
    if not isinstance(his_records, list):
        his_records = [his_records]

    for idx, record in enumerate(his_records):
        record_id = record.get('id', f"record_{idx}")
        if verbose:
            typer.echo(f"  检测记录 {idx + 1}/{len(his_records)}: {record_id}")

        result = detector.detect_record_deviation(record, record_id)
        record_results.append(result)

    # 生成报告
    typer.echo("生成报告...")
    timestamp = batch_id or "batch"

    json_generator = JsonReportGenerator()
    if format == "json":
        report = json_generator.generate_json_report(
            record_results,
            batch_id=timestamp,
            timestamp=timestamp
        )

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        typer.echo(f"JSON报告已生成: {output_path}")
    else:
        # HTML 报告
        html_generator = HtmlReportGenerator()
        report = json_generator.generate_json_report(
            record_results,
            batch_id=timestamp,
            timestamp=timestamp
        )

        # 准备 HTML 模板数据
        deviation_summary = {
            "total_records": len(record_results),
            "total_deviations": sum(len(r.deviations) for r in record_results),
            "compliant_count": sum(1 for r in record_results if r.is_compliant),
            "non_compliant_count": sum(1 for r in record_results if not r.is_compliant)
        }

        deviation_table = []
        for result in record_results:
            for dev in result.deviations:
                deviation_table.append({
                    "field_name": dev.field_name,
                    "deviation_type": dev.deviation_type.value,
                    "his_value": str(dev.actual_value),
                    "standard_value": str(dev.expected_value),
                    "deviation_description": dev.details,
                    "suggestion": dev.suggestion
                })

        html_content = html_generator.generate_html_report_from_dict(
            batch_id=timestamp,
            timestamp=timestamp,
            operator="CLI",
            deviation_summary=deviation_summary,
            deviation_table=deviation_table
        )

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        typer.echo(f"HTML报告已生成: {output_path}")

    # 输出摘要
    total_deviations = sum(len(r.deviations) for r in record_results)
    non_compliant = sum(1 for r in record_results if not r.is_compliant)
    typer.echo(f"\n=== 比对完成 ===")
    typer.echo(f"总记录数: {len(record_results)}")
    typer.echo(f"偏差记录数: {non_compliant}")
    typer.echo(f"偏差总数: {total_deviations}")
    typer.echo(f"合规率: {(len(record_results) - non_compliant) / len(record_results) * 100:.1f}%")

    if total_deviations > 0:
        typer.echo(f"\n详细报告: {output_path}")


if __name__ == "__main__":
    app()