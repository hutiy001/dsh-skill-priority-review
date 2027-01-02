"""Compatibility adapter that makes legacy CLI verdicts conservative.

The legacy implementation remains the matching/report renderer. This adapter
corrects known unsafe verdict shortcuts until the full domain engine migration
is completed. It intentionally refuses to infer that a narrative string is
submitted evidence.
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import sys
from datetime import date

TOOL = Path(__file__).resolve().parents[1] / "tools" / "priority_review.py"
SPEC = importlib.util.spec_from_file_location("priority_review_legacy", TOOL)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load legacy priority_review.py")
legacy = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = legacy
SPEC.loader.exec_module(legacy)

_original_check_case = legacy.check_case
_original_judge = legacy.judge


def _strict_check_case(facts):
    rows = _original_check_case(facts)
    # A missing applicant count is not evidence of a single applicant.
    count = facts.get("applicants_count")
    if count is None:
        for row in rows:
            if row.get("item", "").startswith("第九条：全体申请人同意"):
                row.update(status="unknown",
                           detail="未提供申请人数量，不能推定为单一申请人；需核实申请人/请求主体及全体同意要求。")
    elif isinstance(count, int) and count < 1:
        for row in rows:
            if row.get("item", "").startswith("第九条：全体申请人同意"):
                row.update(status="unknown", detail="申请人数量必须为正整数，当前输入无效。")

    # Article 8 says 'generally not granted'; do not turn this into an
    # absolute statutory prohibition. Preserve it as a review trigger.
    for row in rows:
        if row.get("status") == "fail" and row.get("item", "").startswith("第八条"):
            row.update(status="unknown",
                       detail=row.get("detail", "") + " 条文表述为“一般不予”，不是无例外的绝对禁止；应作为高风险提示并由人工核实适用口径。")

    # The legacy CLI does not yet collect substantive-examination stage as a
    # separate fact. An invention application therefore remains UNKNOWN unless
    # a future caller supplies an explicit verified stage fact.
    if facts.get("type") == "发明":
        stage = facts.get("substantive_exam")
        if stage is True:
            pass
        elif stage is False:
            rows.append({"item": "第四条第（一）项：实质审查阶段",
                         "status": "fail",
                         "detail": "当前确认尚未进入实质审查阶段，不满足发明申请的阶段条件。"})
        else:
            rows.append({"item": "第四条第（一）项：实质审查阶段",
                         "status": "unknown",
                         "detail": "缺少独立的实审阶段核验；首次处理状态不能替代实审阶段事实。"})

    # The scope exclusions are two separate facts; missing values cannot be
    # interpreted as 'not applicable'.
    for key, label in (("pre_review", "保护中心/快速维权中心预审快速审查"),
                       ("bilateral", "双边或多边协议优先审查")):
        if facts.get(key) is None:
            rows.append({"item": "第四条第二款：" + label, "status": "unknown",
                         "detail": "该项事实未核实；需确认是否属于第四条第二款所述其他程序。"})

    request_date = facts.get("request_date")
    parsed_date = None
    if not request_date:
        rows.append({"item": "规则适用日期", "status": "unknown",
                     "detail": "缺少请求日期，不能选择适用的法律规则版本。"})
    else:
        try:
            parsed_date = date.fromisoformat(str(request_date))
        except ValueError:
            for row in rows:
                if row.get("item") == "施行日期":
                    row.update(status="unknown",
                               detail="请求日期格式或日期值无效，必须使用真实的 YYYY-MM-DD 日期。")
            if not any(row.get("item") == "施行日期" for row in rows):
                rows.append({"item": "规则适用日期", "status": "unknown",
                             "detail": "请求日期格式或日期值无效，必须使用真实的 YYYY-MM-DD 日期。"})
    if parsed_date and parsed_date < date(2026, 9, 1):
        for row in rows:
            if row.get("item") == "施行日期":
                row.update(status="unknown",
                           detail="请求日期属于旧办法适用期间；旧办法规则集尚未完成官方核验，不能作确定性判断。")

    # No legal rule set is currently active+verified in the registry. Until
    # official source review and publication, legal conclusions stay provisional.
    rows.append({"item": "法律规则来源核验", "status": "unknown",
                 "detail": "当前 2017/2026 规则集均未完成官方来源核验和发布；本次只能提供预分析，不得给出确定性法律适用结论。"})
    return rows


def _strict_judge(facts, hits, ipc_list, text):
    # Ensure the legacy judge sees corrected fact semantics as well.
    legacy.check_case = _strict_check_case
    stage = globals().get("_CLI_SUBSTANTIVE_EXAM")
    if stage == "yes":
        facts["substantive_exam"] = True
    elif stage == "no":
        facts["substantive_exam"] = False
    result = _original_judge(facts, hits, ipc_list, text)
    grounds = facts.get("grounds") or []
    revised = {}
    for ground, assessment in result.get("grounds", {}).items():
        # Text fields are user assertions, not uploaded/verified evidence objects.
        if ground in (2, 3, 5):
            revised[ground] = ("needs_material",
                "当前输入只是文字说明，未关联可读取、可定位并经审核的证据对象；不得据此认定已有证明材料。")
        elif ground == 4:
            revised[ground] = ("needs_material",
                "已确认境外实审请求与已提交可核验的证明材料是两回事；需关联中国首次申请、相同主题及境外实审请求的文件证据。")
        elif ground == 1:
            revised[ground] = ("needs_human_review",
                "分类表命中仅为统计参照线索；技术实质、创新价值及转化运用前景须人工认定。")
        else:
            revised[ground] = assessment
    if facts.get("type") == "无效":
        # Article 6 is a separate legal pathway and is not yet implemented in
        # the legacy Article 5 grounds evaluator.
        revised = {g: ("needs_human_review",
                       "无效宣告案件应适用办法第六条独立情形；旧评判器当前未实现第六条规则，禁止套用第五条理由。")
                   for g in grounds}
    result["grounds"] = revised

    formal = result.get("formal", [])
    hard_fails = [x for x in formal if x.get("status") == "fail"]
    unknowns = [x for x in formal if x.get("status") == "unknown"]
    not_applicable = any(x.get("status") == "na" and
                         ("第四条第二款" in x.get("item", "")) for x in formal)
    try:
        old_law = date.fromisoformat(str(facts.get("request_date"))) < date(2026, 9, 1)
    except (TypeError, ValueError):
        old_law = False
    if not_applicable:
        result.update(level="NA", verdict="不适用本办法（按相关预审/协议规则处理）")
    elif old_law:
        result.update(level="UNKNOWN", verdict="适用旧办法；当前技能尚未完成旧办法规则库核验，不能按新办法作结论")
        result["limitations"] = ["2017 年令第 76 号规则尚未在版本化规则库中完成核验。"]
    elif hard_fails:
        result.update(level="FAIL", verdict="存在明确不满足项；仍须核对事实来源及条文适用")
    elif not grounds:
        result.update(level="UNKNOWN", verdict="待定（未指定请求理由）")
    elif unknowns or any(v[0] in ("needs_material", "needs_human_review", "weak") for v in revised.values()):
        result.update(level="MAYBE", verdict="待核实/补充证据/人工认定；当前不能认定请求条件已充分满足")
    else:
        result.update(level="UNKNOWN", verdict="尚无足够依据形成确定性结论")
    result["verdict_model"] = "conservative-v2"
    result["evidence_policy"] = "narrative_input_is_not_verified_evidence"
    return result


def main(argv=None):
    legacy.check_case = _strict_check_case
    legacy.judge = _strict_judge
    parser = legacy.build_parser()
    subparsers = next(action for action in parser._actions
                      if isinstance(action, argparse._SubParsersAction))
    subparsers.choices["judge"].add_argument(
        "--substantive-exam", choices=("yes", "no"),
        help="发明申请是否已进入实质审查阶段；必须单独核实")
    args = parser.parse_args(argv)
    if args.cmd == "judge":
        args._substantive_exam_value = args.substantive_exam
        original_func = args.func
        def run_with_stage(parsed):
            parsed_facts = getattr(parsed, "_substantive_exam_value", None)
            global _CLI_SUBSTANTIVE_EXAM
            _CLI_SUBSTANTIVE_EXAM = parsed_facts
            return original_func(parsed)
        args.func = run_with_stage
    return args.func(args)


_CLI_SUBSTANTIVE_EXAM = None


if __name__ == "__main__":
    raise SystemExit(main())
