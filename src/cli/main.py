"""
医疗保障口径偏差检测器 - 主 CLI 入口
支持 compare, export, mapping 等子命令
"""

import typer
from typing import Optional

from src.cli.commands import app as compare_app
from src.cli.export_commands import app as export_app
from src.cli.mapping_commands import app as mapping_app

# 创建主应用
app = typer.Typer(
    name="caliber-detector",
    help="医保口径偏差检测器 CLI",
    add_completion=False,
)

# 注册子命令
app.add_typer(compare_app, name="compare", help="批量比对 HIS 结算数据与口径规则")
app.add_typer(export_app, name="export", help="导出比对历史记录")
app.add_typer(mapping_app, name="mapping", help="映射表管理")


@app.command("version")
def version():
    """显示版本信息"""
    from src.cli import __version__
    typer.echo(f"medical-insurance-caliber-detector v{__version__}")


if __name__ == "__main__":
    app()