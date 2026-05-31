"""
测试 CLI 历史导出命令
"""

import pytest
from typer.testing import CliRunner

from src.cli.export_commands import app as export_app

runner = CliRunner()


def test_export_command_help():
    """测试 export 命令帮助"""
    result = runner.invoke(export_app, ["--help"])
    assert result.exit_code == 0


def test_export_command_missing_params():
    """测试 export 命令 - 缺少必需参数"""
    result = runner.invoke(export_app, [])
    # 应该失败，因为没有提供 batch_id 或 start_date
    assert result.exit_code != 0


def test_export_command_with_batch_id():
    """测试 export 命令 - 提供 batch_id"""
    result = runner.invoke(export_app, [
        "--batch-id", "test-batch-001"
    ])


def test_export_command_with_format():
    """测试 export 命令 - 指定格式"""
    result = runner.invoke(export_app, [
        "--batch-id", "test-batch-001",
        "--format", "json"
    ])


def test_export_command_html_format():
    """测试 export 命令 - HTML 格式"""
    result = runner.invoke(export_app, [
        "--batch-id", "test-batch-001",
        "--format", "html"
    ])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])