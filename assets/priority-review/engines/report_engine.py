"""Deterministic Markdown/JSON reporting from a frozen evaluation snapshot."""
from __future__ import annotations

import json
from typing import Any, Dict


def render_json(snapshot: Dict[str, Any]) -> str:
    return json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _cell(value: Any) -> str:
    """Escape Markdown table cell content without dropping provenance."""
    if value is None:
        return ""
    text = str(value).replace("\\", "\\\\").replace("|", "\\|")
    return text.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def render_markdown(snapshot: Dict[str, Any]) -> str:
    legal = snapshot.get("legal", {})
    classification = snapshot.get("classification", {})
    quality = snapshot.get("quality_gate", {})
    lines = [
        "# 专利优先审查辅助评估报告",
        "",
        f"- 案件编号：{_cell(snapshot.get('case_id'))}",
        f"- 案件版本：{_cell(snapshot.get('case_version'))}",
        f"- 评估编号：{_cell(snapshot.get('evaluation_id'))}",
        f"- 请求提交日期：{_cell(snapshot.get('request_date'))}",
        f"- 案件类型：{_cell(snapshot.get('case_type'))}",
        f"- 输入基线ID：{_cell(snapshot.get('input_baseline_id'))}",
        f"- 基线校验：{_cell(snapshot.get('baseline_valid'))}",
        f"- 法律规则集/版本：{_cell(legal.get('rule_set_id'))}",
        f"- 官方规则来源：{_cell(legal.get('source_url'))}",
        f"- 法律来源核验：{_cell(legal.get('source_verification'))}",
        f"- 规则审核状态：{_cell(legal.get('rule_authoring_status'))}",
        f"- 法律分析状态：{_cell(legal.get('status'))}",
        f"- 质量闸门：{_cell(quality.get('status'))}",
        f"- 最终法律结论许可：{_cell(snapshot.get('final_legal_conclusion_allowed'))}",
        "",
        "> 本报告是辅助预分析，不是国家知识产权局审批意见，也不构成正式法律意见。",
        "",
        "## 一、法律规则核对",
        "",
        "| 规则ID | 条款 | 核对项 | 状态 | 依据来源 | 说明 |",
        "|---|---|---|---|---|---|",
    ]
    for item in legal.get("findings", []):
        lines.append("| " + " | ".join(_cell(item.get(key, ""))
                                       for key in ("rule_id", "article", "title", "status", "source_id", "reason")) + " |")
    lines += ["", "## 二、分类表匹配", "",
              f"- 状态：{classification.get('status')}",
              f"- 输入IPC版本：{classification.get('input_ipc_version')}",
              f"- 版本兼容命中：{len(classification.get('compatible_hits', []))}",
              f"- 跨版本候选（未映射，不作结论）：{len(classification.get('unmapped_candidate_hits', []))}",
              f"- 版本冲突表：{', '.join(classification.get('version_mismatches', [])) or '无'}",
              f"- 分类数据核验：{classification.get('data_provenance', {}).get('source_verification')}",
              f"- 分类行复核：{classification.get('data_provenance', {}).get('dataset_reconciliation')}",
              f"- 当前IPC版本：{classification.get('data_provenance', {}).get('ipc_currency', {}).get('current_cnipa_ipc')}",
              "- 分类表命中仅为统计参照，不等同于法定资格认定。", "",
              "| 分类表条目 | 等级 | 状态 |", "|---|---|---|"]
    for hit in classification.get("hits", []):
        lines.append(f"| {_cell(hit.get('table'))}:{_cell(hit.get('code'))} | {_cell(hit.get('grade'))} | HUMAN_REVIEW |")
    lines += ["", "## 三、证据核验", "",
              "| 请求理由 | 状态 | 证据ID与定位 | 说明 |", "|---|---|---|---|"]
    for item in snapshot.get("evidence", []):
        lines.append("| " + " | ".join(_cell(value) for value in (
            item.get("ground_id"), item.get("status"),
            ", ".join(str(x) for x in item.get("evidence_ids", [])) or "无",
            item.get("reason"))) + " |")
    lines += ["", "## 四、质量闸门", "",
              "| 闸门 | 状态 | 说明 |", "|---|---|---|"]
    for gate in quality.get("gates", []):
        lines.append("| " + " | ".join(_cell(gate.get(key, ""))
                                       for key in ("gate", "status", "detail")) + " |")
    lines += ["", "## 五、限制与人工复核", ""]
    lines.extend(f"- {item}" for item in snapshot.get("limitations", []))
    lines.append("")
    return "\n".join(lines)
