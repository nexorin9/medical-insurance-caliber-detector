"""
医保口径规则解析器核心
支持 JSON/YAML 格式的官方口径规则文件解析
"""

import json
from datetime import date
from pathlib import Path
from typing import Optional

from src.caliber_parser.schema import (
    CaliberRuleSchema,
    CaliberRulesDocument,
    RuleLevel,
)


class CaliberParseError(Exception):
    """口径规则解析错误"""
    pass


class RuleConflictError(Exception):
    """规则冲突错误 - 同一字段有多个口径定义"""
    pass


class CaliberParser:
    """口径规则解析器"""

    def __init__(self):
        self._rules: list[CaliberRuleSchema] = []
        self._document: Optional[CaliberRulesDocument] = None
        self._version_index: dict[str, list[CaliberRuleSchema]] = {}
        self._field_index: dict[str, list[CaliberRuleSchema]] = {}

    def load_rules(self, rules_path: str) -> CaliberRulesDocument:
        """
        从文件加载规则

        Args:
            rules_path: 规则文件路径（JSON 或 YAML）

        Returns:
            CaliberRulesDocument 对象

        Raises:
            CaliberParseError: 解析失败
        """
        path = Path(rules_path)
        if not path.exists():
            raise CaliberParseError(f"规则文件不存在: {rules_path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                if path.suffix.lower() in (".yaml", ".yml"):
                    import yaml
                    data = yaml.safe_load(f)
                else:
                    data = json.load(f)
        except Exception as e:
            raise CaliberParseError(f"规则文件解析失败: {e}")

        try:
            self._document = CaliberRulesDocument(**data)
            self._rules = self._document.rules
            self._build_indices()
            return self._document
        except Exception as e:
            raise CaliberParseError(f"规则数据验证失败: {e}")

    def load_rules_from_dict(self, data: dict) -> CaliberRulesDocument:
        """
        从字典加载规则（用于内存中构造规则）

        Args:
            data: 规则字典

        Returns:
            CaliberRulesDocument 对象
        """
        self._document = CaliberRulesDocument(**data)
        self._rules = self._document.rules
        self._build_indices()
        return self._document

    def validate_schema(self, rules_path: str) -> tuple[bool, Optional[str]]:
        """
        验证规则文件是否符合 Schema

        Args:
            rules_path: 规则文件路径

        Returns:
            (是否有效, 错误信息)
        """
        try:
            self.load_rules(rules_path)
            return True, None
        except CaliberParseError as e:
            return False, str(e)

    def get_field_rules(
        self,
        field_name: str,
        version: Optional[str] = None
    ) -> list[CaliberRuleSchema]:
        """
        获取指定字段的规则

        Args:
            field_name: 字段名
            version: 可选，规则版本过滤

        Returns:
            匹配的规则列表
        """
        if field_name not in self._field_index:
            return []

        rules = self._field_index[field_name]
        if version:
            rules = [r for r in rules if r.version == version]
        return rules

    def get_aggregation_rules(
        self,
        version: Optional[str] = None
    ) -> list[CaliberRuleSchema]:
        """
        获取聚合级规则

        Args:
            version: 可选，规则版本过滤

        Returns:
            聚合级规则列表
        """
        rules = [r for r in self._rules if r.rule_level == RuleLevel.AGGREGATION]
        if version:
            rules = [r for r in rules if r.version == version]
        return rules

    def get_all_versions(self) -> list[str]:
        """获取所有规则版本"""
        return list(self._version_index.keys())

    def get_rules_by_version(self, version: str) -> list[CaliberRuleSchema]:
        """获取指定版本的所有规则"""
        return self._version_index.get(version, [])

    def detect_conflicts(self) -> list[tuple[str, list[CaliberRuleSchema]]]:
        """
        检测规则冲突 - 同一字段有多个口径定义

        Returns:
            冲突列表，每项 (字段名, 规则列表)
        """
        conflicts = []
        for field_name, rules in self._field_index.items():
            if len(rules) > 1:
                versions = set(r.version for r in rules)
                if len(versions) > 1:
                    conflicts.append((field_name, rules))
        return conflicts

    def get_document(self) -> Optional[CaliberRulesDocument]:
        """获取当前加载的规则文档"""
        return self._document

    def _build_indices(self) -> None:
        """构建版本和字段索引"""
        self._version_index.clear()
        self._field_index.clear()

        for rule in self._rules:
            # 版本索引
            if rule.version not in self._version_index:
                self._version_index[rule.version] = []
            self._version_index[rule.version].append(rule)

            # 字段索引（字段级规则）
            if rule.rule_level == RuleLevel.FIELD and rule.field_schemas:
                for field_schema in rule.field_schemas:
                    if field_schema.field_name not in self._field_index:
                        self._field_index[field_schema.field_name] = []
                    self._field_index[field_schema.field_name].append(rule)

    def get_rule_count(self) -> int:
        """获取规则总数"""
        return len(self._rules)

    def get_active_rules(self, as_of_date: Optional[date] = None) -> list[CaliberRuleSchema]:
        """获取指定日期有效的规则"""
        if self._document is None:
            return []
        return self._document.get_active_rules(as_of_date)