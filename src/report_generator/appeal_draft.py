"""
医保口径偏差 - 申诉材料草稿生成器
根据偏差报告自动生成申诉材料初稿
"""

import os
from dataclasses import dataclass
from typing import Optional

from src.comparison_engine.detector import RecordDeviationResult
from src.comparison_engine.classifier import ClassificationResult, ClassificationType


@dataclass
class AppealSection:
    """申诉材料段落"""
    title: str
    content: str


class AppealDraftGenerator:
    """申诉材料草稿生成器"""

    # 归因模板映射：偏差类型 → 归因说明模板
    ATTRIBUTION_TEMPLATES = {
        ClassificationType.DOMAIN_VIOLATION: (
            "经核查，该字段在HIS系统中的取值超出了《{caliber_doc_title}》"
            "所规定的定义域范围。分析原因，可能为：\n"
            "1. 系统在数据录入时未对该字段值进行有效范围校验；\n"
            "2. 院端与医保平台对同一指标的计算口径存在差异。\n"
            "建议对相关业务人员进行口径培训，确保数据录入符合标准定义域要求。"
        ),
        ClassificationType.FORMULA_MISMATCH: (
            "经核查，该字段在HIS系统中的计算结果与《{caliber_doc_title}》"
            "规定的计算公式存在差异。具体表现为：HIS系统按{his_formula}计算，"
            "而标准口径规定应按{standard_formula}计算。\n"
            "分析原因，可能为：\n"
            "1. 系统开发时对计算公式的理解存在偏差；\n"
            "2. 医保平台与HIS系统对公式参数的定义不一致。\n"
            "建议核查计算公式实现逻辑，必要时进行系统改造。"
        ),
        ClassificationType.MISSING_VALUE: (
            "经核查，该字段在HIS系统的结算数据中缺失，"
            "而《{caliber_doc_title}》要求该字段为必填项。\n"
            "分析原因，可能为：\n"
            "1. 数据采集环节存在遗漏；\n"
            "2. 字段映射配置不完整；\n"
            "3. 业务操作未完整录入该字段。\n"
            "建议补充缺失字段数据，完善字段映射配置。"
        ),
        ClassificationType.CALIBER_VERSION_DIFF: (
            "经核查，该数据采用的口径版本与当前执行版本存在差异。\n"
            "分析原因，可能为：\n"
            "1. 系统缓存了旧版口径规则；\n"
            "2. 口径切换期间存在过渡期数据。\n"
            "建议确认当前执行口径版本，确保系统使用最新规则。"
        ),
        ClassificationType.MAPPING_MISSING: (
            "经核查，该字段在院端HIS系统与医保平台的字段映射表中未找到对应映射关系。\n"
            "分析原因，可能为：\n"
            "1. 映射表版本过旧，未包含该字段；\n"
            "2. 该字段为新增字段，尚未纳入映射配置。\n"
            "建议更新字段映射表，确保新增字段及时配置映射关系。"
        ),
    }

    # 默认归因模板
    DEFAULT_ATTRIBUTION_TEMPLATE = (
        "经核查，该笔结算数据存在口径偏差。\n"
        "分析原因，可能为：\n"
        "1. 院端与医保平台对数据口径的理解存在差异；\n"
        "2. 系统对接环节存在映射不完整的情况；\n"
        "3. 部分字段的取值范围或计算规则未及时更新。\n"
        "建议核对原始数据与医保平台返回的结算数据，逐项排查差异原因。"
    )

    def __init__(self, caliber_doc_title: str = "医保医疗护理服务项目操作规范"):
        """
        初始化申诉材料草稿生成器

        Args:
            caliber_doc_title: 口径文档标题（用于参考依据引用）
        """
        self._caliber_doc_title = caliber_doc_title

    def generate_appeal_draft(
        self,
        record_results: list[RecordDeviationResult],
        batch_id: str,
        operator: Optional[str] = None,
        department: Optional[str] = None
    ) -> str:
        """
        生成申诉材料草稿

        Args:
            record_results: 记录偏差结果列表
            batch_id: 批次ID
            operator: 操作员（可选）
            department: 科室（可选）

        Returns:
            Markdown 格式申诉材料草稿
        """
        sections = []

        # 1. 标题
        sections.append(self._generate_title(batch_id))

        # 2. 申诉事由
        sections.append(self._generate_appeal_reason(record_results, batch_id))

        # 3. 差异描述
        sections.append(self._generate_deviation_description(record_results))

        # 4. 归因说明
        sections.append(self._generate_attribution(record_results))

        # 5. 参考依据
        sections.append(self._generate_reference())

        # 6. 附件清单
        sections.append(self._generate_attachment_list(record_results, batch_id))

        # 7. 签署信息
        sections.append(self._generate_signatures(operator, department))

        return "\n\n---\n\n".join(sections)

    def _generate_title(self, batch_id: str) -> str:
        """生成标题段落"""
        return f"# 医保结算口径差异申诉材料\n\n## 申诉批次号：{batch_id}"

    def _generate_appeal_reason(
        self,
        record_results: list[RecordDeviationResult],
        batch_id: str
    ) -> str:
        """生成申诉事由段落"""
        total_records = len(record_results)
        non_compliant_count = sum(1 for r in record_results if not r.is_compliant)
        total_deviations = sum(len(r.deviations) for r in record_results)

        return (
            f"## 一、申诉事由\n\n"
            f"本单位就 **批次{batch_id}** 医保结算数据中存在的口径偏差问题，"
            f"现提交申诉材料进行说明。\n\n"
            f"本次共涉及结算记录 **{total_records}** 笔，经核查发现 **偏差记录 {non_compliant_count} 笔**，"
            f"共计 **偏差事项 {total_deviations} 项**。偏差涉及数据口径理解差异、"
            f"计算公式执行差异、字段映射缺失等多种情形。现将差异原因说明如下，"
            f"恳请贵局审核。"
        )

    def _generate_deviation_description(
        self,
        record_results: list[RecordDeviationResult]
    ) -> str:
        """生成差异描述段落"""
        sections = ["## 二、差异描述\n"]

        for i, result in enumerate(record_results, 1):
            if not result.is_compliant:
                sections.append(f"### 记录 {i}（{result.record_id}）\n")
                sections.append(f"- 记录ID：{result.record_id}")
                sections.append(f"- 偏差数量：{len(result.deviations)} 项\n")

                for dev in result.deviations:
                    sections.append(
                        f"  - **{dev.field_name}**：偏差类型「{self._format_deviation_type(dev.deviation_type.value)}」，"
                        f"HIS值「{dev.actual_value}」，标准值「{dev.expected_value}」"
                    )
                sections.append("")

        return "\n".join(sections) if len(sections) > 1 else "## 二、差异描述\n\n（无偏差记录）"

    def _generate_attribution(self, record_results: list[RecordDeviationResult]) -> str:
        """生成归因说明段落"""
        sections = ["## 三、归因说明\n"]

        # 按偏差类型分组
        deviations_by_type: dict[str, list] = {}
        for result in record_results:
            for dev in result.deviations:
                dev_type = dev.deviation_type.value
                if dev_type not in deviations_by_type:
                    deviations_by_type[dev_type] = []
                deviations_by_type[dev_type].append(dev)

        # 为每种偏差类型生成归因说明
        for dev_type, deviations in deviations_by_type.items():
            template = self.ATTRIBUTION_TEMPLATES.get(dev_type, self.DEFAULT_ATTRIBUTION_TEMPLATE)
            sections.append(f"### {self._format_deviation_type(dev_type)}（共 {len(deviations)} 项）\n")

            # 使用第一条偏差的详情填充模板
            sample_dev = deviations[0]
            content = template.format(
                caliber_doc_title=self._caliber_doc_title,
                his_formula=getattr(sample_dev, 'his_formula', '未明确'),
                standard_formula=getattr(sample_dev, 'standard_formula', '未明确')
            )
            sections.append(content)
            sections.append("")

        return "\n".join(sections)

    def _generate_reference(self) -> str:
        """生成参考依据段落"""
        return (
            "## 四、参考依据\n\n"
            f"1. 《{self._caliber_doc_title}》\n"
            "2. 国家医疗保障局发布的医保结算经办规程\n"
            "3. 本单位HIS系统数据字典及字段映射表（版本：当前生效版本）\n"
            "4. 相关业务操作流程及数据录入规范"
        )

    def _generate_attachment_list(
        self,
        record_results: list[RecordDeviationResult],
        batch_id: str
    ) -> str:
        """生成附件清单段落"""
        total_deviations = sum(len(r.deviations) for r in record_results)

        return (
            "## 五、附件清单\n\n"
            f"1. 偏差明细清单（批次{batch_id}，共 {total_deviations} 项偏差）\n"
            "2. HIS系统结算数据（与医保平台交互原始数据）\n"
            "3. 字段映射配置表（当前生效版本）\n"
            "4. 口径规则文档（适用版本）"
        )

    def _generate_signatures(
        self,
        operator: Optional[str] = None,
        department: Optional[str] = None
    ) -> str:
        """生成签署信息段落"""
        operator_str = operator or "____________"
        department_str = department or "____________"

        return (
            "---\n\n"
            f"**填报科室**：{department_str}\n\n"
            f"**填报人**：{operator_str}\n\n"
            f"**填报日期**：____年____月____日\n\n"
            "---\n\n"
            "*本材料为初稿，仅供内部审核使用，最终提交前请核实内容准确性。*"
        )

    def _format_deviation_type(self, dev_type: str) -> str:
        """格式化偏差类型显示名称"""
        type_mapping = {
            "domain_violation": "定义域超限",
            "formula_mismatch": "计算公式差异",
            "missing_value": "缺失值",
            "caliber_version_diff": "口径版本差",
            "mapping_missing": "映射缺失",
            "type_mismatch": "类型不匹配"
        }
        return type_mapping.get(dev_type, dev_type)

    def export_to_file(self, content: str, output_path: str) -> None:
        """
        将申诉草稿导出到文件

        Args:
            content: 申诉材料内容
            output_path: 输出文件路径
        """
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def to_markdown_string(self, content: str) -> str:
        """
        将申诉草稿转换为 Markdown 字符串（带格式提示）

        Args:
            content: 申诉材料内容

        Returns:
            Markdown 格式字符串
        """
        return content