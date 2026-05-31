"""
历史导出命令 - typer CLI
支持 typer export --batch-id XXX --format jsonl/html
"""

import typer
import json
from pathlib import Path
from typing import Optional
from datetime import datetime

from src.db.comparison_result import ComparisonResultStore

app = typer.Typer(help="历史导出命令")


def _get_store() -> ComparisonResultStore:
    """获取比对结果存储器实例"""
    return ComparisonResultStore()


@app.command("export")
def export(
    batch_id: Optional[str] = typer.Option(None, help="批次ID"),
    format: str = typer.Option("jsonl", help="导出格式: json, jsonl, html"),
    output_path: Optional[Path] = typer.Option(None, help="输出文件路径"),
    start_date: Optional[str] = typer.Option(None, help="开始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = typer.Option(None, help="结束日期 (YYYY-MM-DD)"),
    operator: Optional[str] = typer.Option(None, help="操作员筛选"),
    verbose: bool = typer.Option(False, "--verbose", help="详细输出模式"),
):
    """
    导出比对历史记录
    """
    # 参数验证
    if not batch_id and not start_date:
        typer.echo("错误: 必须提供 --batch-id 或 --start-date", err=True)
        raise typer.Exit(1)

    # 查询历史记录
    typer.echo("查询比对历史...")

    store = _get_store()

    query_params = {}
    if batch_id:
        query_params["batch_id"] = batch_id
    if start_date:
        query_params["start_time"] = start_date
    if end_date:
        query_params["end_time"] = end_date
    if operator:
        query_params["operator"] = operator

    try:
        results = store.query_comparison_history(**query_params)
    except Exception as e:
        typer.echo(f"警告: 查询历史记录失败: {e}", err=True)
        results = []

    if not results:
        typer.echo("未找到符合条件的比对记录")
        if output_path:
            # 创建空结果文件
            if format == "html":
                empty_html = "<html><body><h1>无比对记录</h1></body></html>"
                output_path.write_text(empty_html, encoding='utf-8')
            else:
                with open(output_path, 'w', encoding='utf-8') as f:
                    if format == "jsonl":
                        pass  # 空文件
                    else:
                        json.dump([], f, ensure_ascii=False, indent=2)
            typer.echo(f"空结果已保存: {output_path}")
        return

    typer.echo(f"找到 {len(results)} 条比对记录")

    # 格式化输出
    if format == "json":
        output_data = results
        content = json.dumps(output_data, ensure_ascii=False, indent=2)
    elif format == "jsonl":
        output_data = results
        content = "\n".join(json.dumps(record, ensure_ascii=False) for record in results)
    else:  # html
        content = _generate_html_export(results)

    # 输出
    if output_path:
        output_path.write_text(content, encoding='utf-8')
        typer.echo(f"导出成功: {output_path}")
    else:
        typer.echo(content)

    if verbose:
        typer.echo(f"\n共导出 {len(results)} 条记录")


def _generate_html_export(results: list) -> str:
    """生成 HTML 格式的导出内容"""
    html_header = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>比对历史导出</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        table { border-collapse: collapse; width: 100%; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        th { background-color: #4CAF50; color: white; }
        tr:nth-child(even) { background-color: #f2f2f2; }
    </style>
</head>
<body>
    <h1>医保口径偏差检测 - 比对历史</h1>
    <table>
        <tr>
            <th>批次ID</th>
            <th>时间戳</th>
            <th>操作员</th>
            <th>口径版本</th>
            <th>HIS版本</th>
            <th>偏差数量</th>
        </tr>
"""
    html_rows = ""
    for record in results:
        html_rows += f"""        <tr>
            <td>{record.get('batch_id', '')}</td>
            <td>{record.get('timestamp', '')}</td>
            <td>{record.get('operator', '')}</td>
            <td>{record.get('caliber_version', '')}</td>
            <td>{record.get('his_version', '')}</td>
            <td>{record.get('deviation_count', 0)}</td>
        </tr>
"""
    html_footer = """    </table>
</body>
</html>
"""
    return html_header + html_rows + html_footer


if __name__ == "__main__":
    app()