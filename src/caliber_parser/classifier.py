"""
医保口径规则五级分类校验器
字段级/记录级/聚合级/跨表级/版本级
"""

from typing import Any, Optional

from src.caliber_parser.schema import (
    CaliberFieldSchema,
    CaliberFieldValidator,
    CaliberRuleSchema,
    RuleLevel,
)


class ValidationError(Exception):
    """校验错误"""
    pass


class ClassifierResult:
    """分类校验结果"""

    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.passed: bool = True

    def add_error(self, message: str):
        self.errors.append(message)
        self.passed = False

    def add_warning(self, message: str):
        self.warnings.append(message)

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "errors": self.errors,
            "warnings": self.warnings
        }


class CaliberClassifier:
    """五级分类校验器"""

    def __init__(self):
        self._results: list[ClassifierResult] = []

    def validate_field_level(
        self,
        field_schema: CaliberFieldSchema,
        value: Any
    ) -> ClassifierResult:
        """
        字段级校验 - 单字段定义域校验

        Args:
            field_schema: 字段定义
            value: 待校验值

        Returns:
            校验结果
        """
        result = ClassifierResult()

        # 类型校验
        type_valid, type_msg = CaliberFieldValidator.validate_type(field_schema, value)
        if not type_valid:
            result.add_error(f"类型错误: {type_msg}")
            return result

        # 定义域校验
        if value is not None:
            domain_valid, domain_msg = CaliberFieldValidator.validate_domain(field_schema, value)
            if not domain_valid:
                result.add_error(f"定义域错误: {domain_msg}")

        return result

    def validate_record_level(
        self,
        rule: CaliberRuleSchema,
        record: dict[str, Any]
    ) -> ClassifierResult:
        """
        记录级校验 - 同一记录内字段关联校验

        Args:
            rule: 记录级规则
            record: 记录数据字典

        Returns:
            校验结果
        """
        result = ClassifierResult()

        if not rule.record_constraints:
            result.add_warning("规则无约束条件")
            return result

        for constraint in rule.record_constraints:
            try:
                if not self._evaluate_constraint(constraint, record):
                    result.add_error(f"记录约束不满足: {constraint}")
            except Exception as e:
                result.add_error(f"约束评估失败 [{constraint}]: {e}")

        return result

    def validate_aggregation_level(
        self,
        rule: CaliberRuleSchema,
        aggregated_data: dict[str, Any]
    ) -> ClassifierResult:
        """
        聚合级校验 - 统计口径校验

        Args:
            rule: 聚合级规则
            aggregated_data: 聚合后的数据

        Returns:
            校验结果
        """
        result = ClassifierResult()

        if not rule.aggregation_rules:
            result.add_warning("规则无聚合规则")
            return result

        for key, formula in rule.aggregation_rules.items():
            if key not in aggregated_data:
                result.add_error(f"聚合结果缺少字段: {key}")
            else:
                value = aggregated_data[key]
                if not self._validate_aggregation_formula(formula, value):
                    result.add_warning(f"聚合字段 {key} 值可能异常: {value}")

        return result

    def validate_cross_table_level(
        self,
        rule: CaliberRuleSchema,
        tables_data: dict[str, dict[str, Any]]
    ) -> ClassifierResult:
        """
        跨表级校验 - 多表交叉校验

        Args:
            rule: 跨表级规则
            tables_data: 多表数据字典 {table_name: {field: value}}

        Returns:
            校验结果
        """
        result = ClassifierResult()

        if not rule.cross_table_rules:
            result.add_warning("规则无跨表规则")
            return result

        for cross_rule in rule.cross_table_rules:
            table_name = cross_rule.get("table")
            check_expr = cross_rule.get("check")
            if table_name not in tables_data:
                result.add_error(f"跨表校验失败: 表 {table_name} 不存在")
                continue

            try:
                if not self._evaluate_cross_table_check(check_expr, tables_data):
                    result.add_error(f"跨表校验失败: {check_expr}")
            except Exception as e:
                result.add_error(f"跨表校验评估失败 [{check_expr}]: {e}")

        return result

    def validate_version_level(
        self,
        rule: CaliberRuleSchema,
        historical_data: Optional[dict[str, Any]] = None
    ) -> ClassifierResult:
        """
        版本级校验 - 口径版本变更校验

        Args:
            rule: 版本级规则
            historical_data: 历史版本数据（可选）

        Returns:
            校验结果
        """
        result = ClassifierResult()

        if not rule.version_changes:
            result.add_warning("规则无版本变更记录")
            return result

        for change in rule.version_changes:
            change_type = change.get("change_type")
            field = change.get("field")
            if not change_type or not field:
                result.add_error("版本变更记录格式错误: 缺少 change_type 或 field")
                continue

            if change_type == "formula_adjusted":
                old_formula = change.get("old_formula")
                new_formula = change.get("new_formula")
                if not old_formula or not new_formula:
                    result.add_warning(f"公式调整记录不完整: {field}")

        return result

    def _evaluate_constraint(
        self,
        constraint: str,
        record: dict[str, Any]
    ) -> bool:
        """
        评估约束条件

        Args:
            constraint: 约束表达式（如 "patient_id is not null"）
            record: 记录数据

        Returns:
            是否满足约束
        """
        # Simple constraint evaluation for common patterns
        constraint = constraint.strip()

        # Handle "field is not null"
        if " is not null" in constraint:
            field_name = constraint.split(" is not null")[0].strip()
            return field_name in record and record[field_name] is not None

        # Handle "field >= value" or "field > value" or "field <= value" or "field < value"
        import re
        match = re.match(r"(\w+)\s*(>=|>|<=|<|==|!=)\s*(.+)", constraint)
        if match:
            field_name, op, value = match.groups()
            if field_name not in record:
                return False
            field_value = record[field_name]
            if field_value is None:
                return False
            try:
                compare_value = float(value.strip())
                field_num = float(field_value)
                if op == ">=":
                    return field_num >= compare_value
                elif op == ">":
                    return field_num > compare_value
                elif op == "<=":
                    return field_num <= compare_value
                elif op == "<":
                    return field_num < compare_value
                elif op == "==":
                    return field_num == compare_value
                elif op == "!=":
                    return field_num != compare_value
            except (ValueError, TypeError):
                return str(field_value) != value.strip()

        return True

    def _validate_aggregation_formula(self, formula: str, value: Any) -> bool:
        """
        验证聚合公式结果是否合理

        Args:
            formula: 聚合公式（如 "SUM(amount)"）
            value: 实际值

        Returns:
            是否合理
        """
        if value is None:
            return False

        # Basic sanity checks
        if isinstance(value, (int, float)):
            # Negative values might be suspicious for most aggregations
            if value < 0:
                return False

        return True

    def _evaluate_cross_table_check(
        self,
        check_expr: str,
        tables_data: dict[str, dict[str, Any]]
    ) -> bool:
        """
        评估跨表校验表达式

        Args:
            check_expr: 校验表达式（如 "settlement_amount_sum = detail_sum"）
            tables_data: 多表数据

        Returns:
            是否通过校验
        """
        import re

        # Simple equality check: field1 = field2
        match = re.match(r"(\w+)\s*=\s*(\w+)", check_expr)
        if match:
            left = match.group(1)
            right = match.group(2)

            # Try to find values in tables
            left_value = self._find_field_value(left, tables_data)
            right_value = self._find_field_value(right, tables_data)

            if left_value is None or right_value is None:
                return False

            try:
                return abs(float(left_value) - float(right_value)) < 0.01
            except (ValueError, TypeError):
                return str(left_value) == str(right_value)

        return True

    def _find_field_value(
        self,
        field_or_expr: str,
        tables_data: dict[str, dict[str, Any]]
    ) -> Optional[Any]:
        """
        在多表数据中查找字段值

        Args:
            field_or_expr: 字段名或表达式
            tables_data: 多表数据

        Returns:
            字段值
        """
        # Look for field in all tables
        for table_name, table_data in tables_data.items():
            if field_or_expr in table_data:
                return table_data[field_or_expr]

        # Check for _sum suffix patterns (e.g., settlement_amount_sum)
        if field_or_expr.endswith("_sum"):
            base_field = field_or_expr[:-4]  # Remove _sum
            for table_name, table_data in tables_data.items():
                if base_field in table_data:
                    # This is an aggregated value, return as-is
                    return table_data.get(field_or_expr)

        return None