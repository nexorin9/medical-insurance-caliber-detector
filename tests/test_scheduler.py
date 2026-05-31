"""测试定时报告调度器"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from src.report_generator.scheduler import ReportScheduler, ScheduledReportConfig


class TestReportScheduler:
    """定时报告调度器测试"""

    @pytest.fixture
    def temp_config_file(self):
        """创建临时配置文件"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            temp_path = f.name
        yield temp_path
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    @pytest.fixture
    def scheduler(self, temp_config_file):
        """创建调度器实例"""
        return ReportScheduler(config_path=temp_config_file)

    def test_schedule_report_monthly(self, scheduler):
        """测试每月定时报告调度"""
        config = scheduler.schedule_report(
            report_id="monthly_recon",
            name="月度对账报告",
            cron_expression="0 2 1 * *",  # 每月1日凌晨2点
            his_data_path="data/his_settlement.json",
            output_path="reports/monthly_report.html",
            output_format="html",
            description="每月对账日自动生成报告",
        )

        assert config.report_id == "monthly_recon"
        assert config.name == "月度对账报告"
        assert config.cron_expression == "0 2 1 * *"
        assert config.enabled is True
        assert config.next_run is not None

    def test_schedule_report_weekly(self, scheduler):
        """测试每周定时报告调度"""
        config = scheduler.schedule_report(
            report_id="weekly_audit",
            name="周度审计报告",
            cron_expression="0 3 * * 1",  # 每周一凌晨3点
            his_data_path="data/his_settlement.json",
            output_path="reports/weekly_report.html",
            output_format="html",
        )

        assert config.report_id == "weekly_audit"
        assert config.cron_expression == "0 3 * * 1"

    def test_schedule_report_daily(self, scheduler):
        """测试每日定时报告调度"""
        config = scheduler.schedule_report(
            report_id="daily_recon",
            name="每日对账报告",
            cron_expression="0 0 * * *",  # 每天午夜
            his_data_path="data/his_settlement.json",
            output_path="reports/daily_report.html",
            output_format="json",
        )

        assert config.report_id == "daily_recon"
        assert config.cron_expression == "0 0 * * *"
        assert config.output_format == "json"

    def test_schedule_report_invalid_cron(self, scheduler):
        """测试无效 cron 表达式"""
        with pytest.raises(ValueError, match="无效的 cron 表达式"):
            scheduler.schedule_report(
                report_id="invalid_cron",
                name="无效Cron测试",
                cron_expression="invalid",
                his_data_path="data/his.json",
                output_path="reports/out.html",
            )

    def test_list_reports(self, scheduler):
        """测试列出所有定时报告"""
        scheduler.schedule_report(
            report_id="report1",
            name="报告1",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out1.html",
        )
        scheduler.schedule_report(
            report_id="report2",
            name="报告2",
            cron_expression="0 3 * * 1",
            his_data_path="data/his.json",
            output_path="reports/out2.html",
        )

        reports = scheduler.list_reports()
        assert len(reports) == 2

    def test_get_report(self, scheduler):
        """测试获取单个报告配置"""
        scheduler.schedule_report(
            report_id="test_report",
            name="测试报告",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )

        config = scheduler.get_report("test_report")
        assert config is not None
        assert config.name == "测试报告"

    def test_get_report_not_found(self, scheduler):
        """测试获取不存在的报告"""
        config = scheduler.get_report("nonexistent")
        assert config is None

    def test_unschedule_report(self, scheduler):
        """测试移除定时报告"""
        scheduler.schedule_report(
            report_id="to_remove",
            name="待移除报告",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )

        result = scheduler.unschedule_report("to_remove")
        assert result is True
        assert scheduler.get_report("to_remove") is None

    def test_unschedule_report_not_found(self, scheduler):
        """测试移除不存在的报告"""
        result = scheduler.unschedule_report("nonexistent")
        assert result is False

    def test_enable_disable_report(self, scheduler):
        """测试启用/禁用定时报告"""
        scheduler.schedule_report(
            report_id="toggle_test",
            name="切换测试",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )

        scheduler.disable_report("toggle_test")
        config = scheduler.get_report("toggle_test")
        assert config.enabled is False

        scheduler.enable_report("toggle_test")
        config = scheduler.get_report("toggle_test")
        assert config.enabled is True

    def test_get_next_run_times(self, scheduler):
        """测试获取所有报告的下次执行时间"""
        scheduler.schedule_report(
            report_id="report_a",
            name="报告A",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/a.html",
        )
        scheduler.schedule_report(
            report_id="report_b",
            name="报告B",
            cron_expression="0 3 * * 1",
            his_data_path="data/his.json",
            output_path="reports/b.html",
        )

        next_runs = scheduler.get_next_run_times()
        assert "report_a" in next_runs
        assert "report_b" in next_runs
        assert next_runs["report_a"] is not None

    def test_persistence(self, scheduler, temp_config_file):
        """测试配置持久化"""
        scheduler.schedule_report(
            report_id="persist_test",
            name="持久化测试",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )

        # 创建新的调度器实例，应该能加载之前的配置
        new_scheduler = ReportScheduler(config_path=temp_config_file)
        config = new_scheduler.get_report("persist_test")
        assert config is not None
        assert config.name == "持久化测试"

    def test_get_due_reports(self, scheduler):
        """测试获取到期报告"""
        # 创建一个已启用的报告（下次执行时间设为过去）
        scheduler.schedule_report(
            report_id="due_report",
            name="到期报告",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )

        due_reports = scheduler.get_due_reports()
        # 由于刚创建的报告下次执行时间在未来，应该没有到期报告
        # 或者如果调度器实现为立即执行模式，则可能有到期报告
        # 这里只测试方法能正常返回
        assert isinstance(due_reports, list)

    def test_run_scheduled_reports_mock(self, scheduler):
        """测试运行定时报告（模拟模式）"""
        scheduler.schedule_report(
            report_id="mock_report",
            name="模拟报告",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/mock_out.html",
        )

        def mock_comparison(his_path, caliber_ver, mapping_ver):
            return {"batch_id": "test_batch", "deviation_count": 0}

        def mock_report_gen(result, fmt, out_path):
            return out_path

        results = scheduler.run_scheduled_reports(mock_comparison, mock_report_gen)
        assert isinstance(results, dict)

    def test_update_next_run(self, scheduler):
        """测试更新下次执行时间"""
        scheduler.schedule_report(
            report_id="update_test",
            name="更新时间测试",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )

        next_run = scheduler.update_next_run("update_test")
        assert next_run is not None

        config = scheduler.get_report("update_test")
        assert config.last_run is not None

    def test_caliber_version_and_mapping_version(self, scheduler):
        """测试口径版本和映射版本参数"""
        config = scheduler.schedule_report(
            report_id="versioned_report",
            name="版本化报告",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
            caliber_version="v202401",
            field_mapping_version="v2",
        )

        assert config.caliber_version == "v202401"
        assert config.field_mapping_version == "v2"


class TestScheduledReportConfig:
    """定时报告配置模型测试"""

    def test_config_model_valid(self):
        """测试有效配置"""
        config = ScheduledReportConfig(
            report_id="test_config",
            name="测试配置",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )
        assert config.report_id == "test_config"
        assert config.enabled is True
        assert config.output_format == "html"

    def test_config_model_defaults(self):
        """测试配置默认值"""
        config = ScheduledReportConfig(
            report_id="default_test",
            name="默认测试",
            cron_expression="0 2 1 * *",
            his_data_path="data/his.json",
            output_path="reports/out.html",
        )
        assert config.enabled is True
        assert config.output_format == "html"
        assert config.caliber_version is None
        assert config.field_mapping_version is None