"""Deterministic Markdown/JSON reporting from a frozen evaluation snapshot."""
from __future__ import annotations

import json
from typing import Any, Dict


def render_json(snapshot: Dict[str, Any]) -> str:
    return json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def render_markdown(snapshot: Dict[str, Any]) -> str:
    lines = [
        "# 专利优先审查辅助评估报告",
        "",
        f"- 案件编号：{snapshot.get('case_id')}",
        f"- 案件版本：{snapshot.get('case_version')}",
        f"- 评估编号：{snapshot.get('evaluation_id')}",
        f"- 请求提交日期：{snapshot.get('request_date')}",
        f"- 案件类型：{snapshot.get('case_type')}",
        f"- 法律规则集：{snapshot.get('legal', {}).get('rule_set_id')}",
        f"- 官方规则来源：{snapshot.get('legal', {}).get('source_url')}",
        f"- 法律来源核验：{snapshot.get('legal', {}).get('source_verification')}",
        f"- 规则审核状态：{snapshot.get('legal', {}).get('rule_authoring_status')}",
        f"- 法律分析状态：{snapshot.get('legal', {}).get('status')}",
        f"- 质量闸门：{snapshot.get('quality_gate', {}).get('status')}",
        f"- 最终法律结论许可：{snapshot.get('final_legal_conclusion_allowed')}",
        "",
        "> 本报告是辅助预分析，不是国家知识产权局审批意见，也不构成正式法律意见。",
        "",
        "## 一、法律规则核对",
        "",
        "| 条款 | 核对项 | 状态 | 说明 |",
        "|---|---|---|---|",
    ]
    for item in snapshot.get("legal", {}).get("findings", []):
        lines.append(f"| {item.get('article','')} | {item.get('title','')} | {item.get('status','')} | {item.get('reason','')} |")
    lines += ["", "## 二、分类表匹配", "",
              f"- 状态：{snapshot.get('classification', {}).get('status')}",
              f"- 输入IPC版本：{snapshot.get('classification', {}).get('input_ipc_version')}",
              f"- 版本兼容命中：{len(snapshot.get('classification', {}).get('compatible_hits', []))}",
              f"- 跨版本候选（未映射，不作结论）：{len(snapshot.get('classification', {}).get('unmapped_candidate_hits', []))}",
              f"- 分类数据核验：{snapshot.get('classification', {}).get('data_provenance', {}).get('source_verification')}",
              f"- 分类行复核：{snapshot.get('classification', {}).get('data_provenance', {}).get('dataset_reconciliation')}",
              f"- 当前IPC版本：{snapshot.get('classification', {}).get('data_provenance', {}).get('ipc_currency', {}).get('current_cnipa_ipc')}",
              "- 分类表命中仅为统计参照，不等同于法定资格认定。", "",
              "## 三、证据核验", "",
              "| 请求理由 | 状态 | 说明 |", "|---|---|---|"]
    for item in snapshot.get("evidence", []):
        lines.append(f"| {item.get('ground_id')} | {item.get('status')} | {item.get('reason')} |")
    lines += ["", "## 四、质量闸门", "",
              "| 闸门 | 状态 | 说明 |", "|---|---|---|"]
    for gate in snapshot.get("quality_gate", {}).get("gates", []):
        lines.append(f"| {gate.get('gate')} | {gate.get('status')} | {gate.get('detail')} |")
    lines += ["", "## 五、限制与人工复核", ""]
    lines.extend(f"- {item}" for item in snapshot.get("limitations", []))
    lines.append("")
    return "\n".join(lines)
