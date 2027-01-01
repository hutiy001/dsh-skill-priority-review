#!/usr/bin/env python3
"""V2 evaluation CLI; accepts normalized JSON rather than ambiguous CLI assertions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engines.evaluation_service import evaluate_case
from engines.report_engine import render_json, render_markdown
from storage.json_repository import JsonRepository


def main(argv=None):
    parser = argparse.ArgumentParser(prog="priority-review-v2")
    sub = parser.add_subparsers(dest="command", required=True)
    evaluate = sub.add_parser("evaluate", help="evaluate a normalized case JSON")
    evaluate.add_argument("--case", required=True, help="case JSON file")
    evaluate.add_argument("--evidence", help="evidence JSON array")
    evaluate.add_argument("--json", dest="json_out", required=True)
    evaluate.add_argument("--md", dest="md_out", required=True)
    evaluate.add_argument("--store", help="optional local directory for immutable evaluation snapshots; choose a secure location")
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8")) if args.evidence else None
        registry = ROOT / "data/legal/registry.json"
        manifest = ROOT / "data/source-manifest.json"
        repository = JsonRepository(args.store) if args.store else None
        snapshot = evaluate_case(case, str(registry), str(manifest), evidence, repository)
        Path(args.json_out).write_text(render_json(snapshot), encoding="utf-8")
        Path(args.md_out).write_text(render_markdown(snapshot), encoding="utf-8")
        print(json.dumps({"evaluation_id": snapshot["evaluation_id"],
                          "release_status": snapshot["release_status"],
                          "quality_gate": snapshot["quality_gate"]["status"],
                          "final_legal_conclusion_allowed": snapshot["final_legal_conclusion_allowed"]},
                         ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
