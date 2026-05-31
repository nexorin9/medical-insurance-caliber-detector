"""
映射表管理命令 - typer CLI
支持 typer mapping list、typer mapping import mapping.yaml、typer mapping activate v2
"""

import typer
from typing import Optional

from src.field_mapper.loader import FieldMappingLoader

app = typer.Typer(help="映射表管理命令")


@app.command("list")
def list_mappings(
    verbose: bool = typer.Option(False, "--verbose", help="详细输出模式"),
):
    """
    列出所有映射表
    """
    loader = FieldMappingLoader()

    try:
        mappings = loader.list_mappings()
    except Exception as e:
        typer.echo(f"错误: 无法列出映射表: {e}", err=True)
        raise typer.Exit(1)

    if not mappings:
        typer.echo("未找到映射表")
        return

    typer.echo(f"找到 {len(mappings)} 个映射表:\n")

    for mapping in mappings:
        version = mapping.get('version', 'unknown')
        active = mapping.get('active', False)
        path = mapping.get('path', '')
        active_str = "[激活]" if active else ""
        typer.echo(f"  版本: {version} {active_str}")
        if verbose and path:
            typer.echo(f"    路径: {path}")
        typer.echo()


@app.command("import")
def import_mapping(
    mapping_file: str = typer.Argument(..., help="映射表YAML文件路径"),
    activate: bool = typer.Option(False, "--activate", help="导入后立即激活"),
    verbose: bool = typer.Option(False, "--verbose", help="详细输出模式"),
):
    """
    导入映射表
    """
    import os
    from pathlib import Path

    if not os.path.exists(mapping_file):
        typer.echo(f"错误: 映射表文件不存在: {mapping_file}", err=True)
        raise typer.Exit(1)

    typer.echo(f"导入映射表: {mapping_file}")

    loader = FieldMappingLoader()

    try:
        mapping_config = loader.load(mapping_file)
        version = mapping_config.mapping_table.version
        typer.echo(f"映射表导入成功: 版本 {version}")

        if activate:
            loader.activate_mapping(version)
            typer.echo(f"映射表 {version} 已激活")

        if verbose:
            typer.echo(f"\n映射表详情:")
            typer.echo(f"  版本: {version}")
            typer.echo(f"  生效日期: {mapping_config.mapping_table.effective_date}")
            typer.echo(f"  字段数量: {len(mapping_config.field_mappings)}")

    except Exception as e:
        typer.echo(f"错误: 导入映射表失败: {e}", err=True)
        raise typer.Exit(1)


@app.command("activate")
def activate_mapping(
    version: str = typer.Argument(..., help="要激活的映射表版本"),
    verbose: bool = typer.Option(False, "--verbose", help="详细输出模式"),
):
    """
    激活指定版本的映射表
    """
    loader = FieldMappingLoader()

    try:
        # 检查版本是否存在
        mapping_config = loader.get_mapping(version)
        if not mapping_config:
            typer.echo(f"错误: 映射表版本 {version} 不存在", err=True)
            raise typer.Exit(1)

        # 激活映射表
        loader.activate_mapping(version)
        typer.echo(f"映射表 {version} 已激活")

        if verbose:
            typer.echo(f"\n激活的映射表详情:")
            typer.echo(f"  版本: {version}")
            typer.echo(f"  生效日期: {mapping_config.mapping_table.effective_date}")
            typer.echo(f"  字段数量: {len(mapping_config.field_mappings)}")

    except Exception as e:
        typer.echo(f"错误: 激活映射表失败: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()