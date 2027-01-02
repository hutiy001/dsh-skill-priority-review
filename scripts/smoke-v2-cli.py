#!/usr/bin/env python3
"""Smoke-test V2 document ingestion, immutable baseline freeze and evaluation."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    store = Path(temp) / "secure-case-store"
    source_doc = Path(temp) / "application.txt"
    source_doc.write_text("发明专利技术方案示例。", encoding="utf-8")
    case_out = Path(temp) / "frozen-case.json"
    json_out = Path(temp) / "result.json"
    md_out = Path(temp) / "report.md"

    freeze_command = [
        sys.executable, str(ROOT / "assets/priority-review/tools/v2_cli.py"),
        "freeze", "--case", str(ROOT / "assets/priority-review/examples/case.v2.example.json"),
        "--document", str(source_doc), "--store", str(store),
        "--case-out", str(case_out),
    ]
    frozen = subprocess.run(freeze_command, cwd=str(ROOT), text=True, capture_output=True)
    if frozen.returncode != 0:
        print(frozen.stdout)
        print(frozen.stderr, file=sys.stderr)
        raise SystemExit(frozen.returncode)
    frozen_case = json.loads(case_out.read_text(encoding="utf-8"))
    assert frozen_case["input_baseline_id"]

    evaluate_command = [
        sys.executable, str(ROOT / "assets/priority-review/tools/v2_cli.py"),
        "evaluate", "--case", str(case_out), "--store", str(store),
        "--json", str(json_out), "--md", str(md_out),
    ]
    result = subprocess.run(evaluate_command, cwd=str(ROOT), text=True, capture_output=True)
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(result.returncode)
    snapshot = json.loads(json_out.read_text(encoding="utf-8"))
    report = md_out.read_text(encoding="utf-8")
    assert snapshot["final_legal_conclusion_allowed"] is False
    assert snapshot["legal"]["status"].startswith("PROVISIONAL_")
    assert snapshot["baseline_valid"] is True
    assert snapshot["quality_gate"]["gates"][0]["status"] == "PASS"
    assert snapshot["quality_gate"]["gates"][1]["status"] == "PASS"
    assert "辅助评估报告" in report

    # Deterministic re-evaluation of the same frozen baseline must be idempotent.
    repeat = subprocess.run(evaluate_command, cwd=str(ROOT), text=True, capture_output=True)
    if repeat.returncode != 0:
        print(repeat.stdout)
        print(repeat.stderr, file=sys.stderr)
        raise SystemExit(repeat.returncode)
    assert json.loads(json_out.read_text(encoding="utf-8")) == snapshot
    assert md_out.read_text(encoding="utf-8") == report
    print("V2 CLI FREEZE + EVALUATE SMOKE TEST: PASS")
