#!/usr/bin/env python3
"""Smoke-test the documented V2 CLI and its JSON/Markdown outputs."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    json_out = Path(temp) / "result.json"
    md_out = Path(temp) / "report.md"
    source_doc = Path(temp) / "application.txt"
    source_doc.write_text("发明专利技术方案示例。", encoding="utf-8")
    command = [
        sys.executable,
        str(ROOT / "assets/priority-review/tools/v2_cli.py"),
        "evaluate",
        "--case", str(ROOT / "assets/priority-review/examples/case.v2.example.json"),
        "--document", str(source_doc),
        "--json", str(json_out),
        "--md", str(md_out),
    ]
    result = subprocess.run(command, cwd=str(ROOT), text=True, capture_output=True)
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(result.returncode)
    snapshot = json.loads(json_out.read_text(encoding="utf-8"))
    report = md_out.read_text(encoding="utf-8")
    assert snapshot["final_legal_conclusion_allowed"] is False
    assert len(snapshot["classification"]["data_provenance"]["datasets"]) == 3
    assert snapshot["legal"]["status"].startswith("PROVISIONAL_")
    assert snapshot["quality_gate"]["status"] != "PASS"
    assert "辅助评估报告" in report
    print("V2 CLI SMOKE TEST: PASS")
