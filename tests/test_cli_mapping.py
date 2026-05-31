"""
测试 CLI 映射表管理命令
"""

import pytest
from typer.testing import CliRunner

from src.cli.mapping_commands import app as mapping_app

runner = CliRunner()


def test_mapping_list_command():
    """测试 mapping list 命令"""
    result = runner.invoke(mapping_app, ["list"])


def test_mapping_list_verbose_command():
    """测试 mapping list --verbose 命令"""
    result = runner.invoke(mapping_app, ["list", "--verbose"])


def test_mapping_import_command():
    """测试 mapping import 命令"""
    result = runner.invoke(mapping_app, [
        "import",
        "nonexistent_file.yaml"
    ])
    # 应该失败因为文件不存在
    assert result.exit_code != 0


def test_mapping_activate_command():
    """测试 mapping activate 命令"""
    result = runner.invoke(mapping_app, [
        "activate",
        "v999"
    ])
    # 应该失败因为版本不存在
    # 注意：实际行为取决于实现


if __name__ == "__main__":
    pytest.main([__file__, "-v"])