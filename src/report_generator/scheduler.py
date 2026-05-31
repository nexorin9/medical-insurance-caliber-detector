"""定时报告调度器 - 支持配置定时生成报告（如每月对账日）"""
import json
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Callable
from croniter import croniter
from pydantic import BaseModel, Field


class ScheduledReportConfig(BaseModel):
    """定时报告配置"""
    report_id: str = Field(..., description="报告配置唯一标识")
    name: str = Field(..., description="报告名称")
    cron_expression: str = Field(..., description="Cron表达式，支持每月/每周/每日")
    caliber_version: Optional[str] = Field(None, description="使用的口径规则版本")
    field_mapping_version: Optional[str] = Field(None, description="使用的字段映射版本")
    his_data_path: str = Field(..., description="HIS数据文件路径")
    output_path: str = Field(..., description="报告输出路径")
    output_format: str = Field(default="html", description="输出格式: json/html")
    enabled: bool = Field(default=True, description="是否启用")
    last_run: Optional[datetime] = Field(None, description="上次执行时间")
    next_run: Optional[datetime] = Field(None, description="下次执行时间")
    description: Optional[str] = Field(None, description="报告描述")


class ReportScheduler:
    """定时报告调度器"""

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or "data/scheduled_reports.json"
        self.scheduled_reports: Dict[str, ScheduledReportConfig] = {}
        self._load_configs()

    def _load_configs(self) -> None:
        """从配置文件加载定时报告配置"""
        config_file = Path(self.config_path)
        if config_file.exists():
            with open(config_file, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if not content:
                    return
                data = json.loads(content)
                for item in data.get("scheduled_reports", []):
                    config = ScheduledReportConfig(**item)
                    self.scheduled_reports[config.report_id] = config

    def _save_configs(self) -> None:
        """保存定时报告配置到文件"""
        config_file = Path(self.config_path)
        config_file.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "scheduled_reports": [
                config.model_dump(mode="json") for config in self.scheduled_reports.values()
            ]
        }
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def schedule_report(
        self,
        report_id: str,
        name: str,
        cron_expression: str,
        his_data_path: str,
        output_path: str,
        caliber_version: Optional[str] = None,
        field_mapping_version: Optional[str] = None,
        output_format: str = "html",
        description: Optional[str] = None,
    ) -> ScheduledReportConfig:
        """添加定时报告配置"""
        # 验证 cron 表达式
        if not croniter.is_valid(cron_expression):
            raise ValueError(f"无效的 cron 表达式: {cron_expression}")

        now = datetime.now()
        cron = croniter(cron_expression, now)
        next_run_time = cron.get_next(datetime)

        config = ScheduledReportConfig(
            report_id=report_id,
            name=name,
            cron_expression=cron_expression,
            his_data_path=his_data_path,
            output_path=output_path,
            caliber_version=caliber_version,
            field_mapping_version=field_mapping_version,
            output_format=output_format,
            enabled=True,
            next_run=next_run_time,
            description=description,
        )

        self.scheduled_reports[report_id] = config
        self._save_configs()
        return config

    def unschedule_report(self, report_id: str) -> bool:
        """移除定时报告配置"""
        if report_id in self.scheduled_reports:
            del self.scheduled_reports[report_id]
            self._save_configs()
            return True
        return False

    def get_report(self, report_id: str) -> Optional[ScheduledReportConfig]:
        """获取定时报告配置"""
        return self.scheduled_reports.get(report_id)

    def list_reports(self) -> List[ScheduledReportConfig]:
        """列出所有定时报告"""
        return list(self.scheduled_reports.values())

    def get_due_reports(self) -> List[ScheduledReportConfig]:
        """获取所有到期的定时报告"""
        now = datetime.now()
        due_reports = []
        for config in self.scheduled_reports.values():
            if not config.enabled:
                continue
            if config.next_run and config.next_run <= now:
                due_reports.append(config)
        return due_reports

    def update_next_run(self, report_id: str) -> Optional[datetime]:
        """更新报告的下次执行时间"""
        config = self.scheduled_reports.get(report_id)
        if not config:
            return None

        now = datetime.now()
        cron = croniter(config.cron_expression, now)
        next_run_time = cron.get_next(datetime)
        config.next_run = next_run_time
        config.last_run = now
        self._save_configs()
        return next_run_time

    def run_scheduled_reports(
        self,
        comparison_func: Callable[[str, str, str], Dict[str, Any]],
        report_generator_func: Callable[[Dict[str, Any], str, str], str],
    ) -> Dict[str, Any]:
        """执行所有到期的定时报告

        Args:
            comparison_func: 比对函数签名 (his_data_path, caliber_rules_path, field_mapping_path) -> comparison_result
            report_generator_func: 报告生成函数签名 (comparison_result, output_format, output_path) -> output_path

        Returns:
            执行结果字典 {report_id: {status, message, output_path}}
        """
        results = {}
        due_reports = self.get_due_reports()

        for config in due_reports:
            try:
                # 调用比对引擎
                comparison_result = comparison_func(
                    config.his_data_path,
                    config.caliber_version,
                    config.field_mapping_version,
                )

                # 生成报告
                output_path = report_generator_func(
                    comparison_result,
                    config.output_format,
                    config.output_path,
                )

                # 更新下次执行时间
                self.update_next_run(config.report_id)

                results[config.report_id] = {
                    "status": "success",
                    "message": "报告生成成功",
                    "output_path": output_path,
                    "executed_at": datetime.now().isoformat(),
                }

            except Exception as e:
                results[config.report_id] = {
                    "status": "error",
                    "message": str(e),
                    "executed_at": datetime.now().isoformat(),
                }

        return results

    def get_next_run_times(self) -> Dict[str, Optional[datetime]]:
        """获取所有定时报告的下次执行时间"""
        return {report_id: config.next_run for report_id, config in self.scheduled_reports.items()}

    def enable_report(self, report_id: str) -> bool:
        """启用定时报告"""
        config = self.scheduled_reports.get(report_id)
        if config:
            config.enabled = True
            self._save_configs()
            return True
        return False

    def disable_report(self, report_id: str) -> bool:
        """禁用定时报告"""
        config = self.scheduled_reports.get(report_id)
        if config:
            config.enabled = False
            self._save_configs()
            return True
        return False