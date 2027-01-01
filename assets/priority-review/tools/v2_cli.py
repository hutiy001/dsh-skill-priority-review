#!/usr/bin/env python3
"""V2 CLI for local document ingestion, baseline freeze and case evaluation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.case_manager import build_baseline
from engines.evaluation_service import evaluate_case
from engines.report_engine import render_json, render_markdown
from engines.document_engine import parse_document
from storage.json_repository import JsonRepository


def _prepare_case(case_path: str, evidence_path: str = None, document_paths=None):
    case = json.loads(Path(case_path).read_text(encoding="utf-8"))
    evidence = json.loads(Path(evidence_path).read_text(encoding="utf-8")) if evidence_path else None
    if evidence is not None:
        if not isinstance(evidence, list):
            raise ValueError("evidence JSON must be an array")
        case["evidence"] = evidence
    extracted_text = []
    case.setdefault("documents", [])
    for document_path in document_paths or []:
        parsed = parse_document(document_path)
        extracted_text.append(parsed["text"])
        case["documents"].append({
            "document_id": parsed["document_id"],
            "file_name": parsed["file_name"],
            "media_type": parsed["media_type"],
            "size_bytes": parsed["size_bytes"],
            "source_hash": parsed["source_hash"],
            "extraction_status": "extracted",
            "warnings": parsed["warnings"],
        })
    if extracted_text:
        case["patent_text"] = "\n".join(
            part for part in [case.get("patent_text", "")] + extracted_text if part
        )
    return case


def main(argv=None):
    parser = argparse.ArgumentParser(prog="priority-review-v2")
    sub = parser.add_subparsers(dest="command", required=True)

    freeze = sub.add_parser("freeze", help="ingest sources and freeze an immutable case baseline")
    freeze.add_argument("--case", required=True, help="normalized case JSON")
    freeze.add_argument("--case-out", required=True, help="output JSON with input_baseline_id")
    freeze.add_argument("--evidence", help="evidence JSON array")
    freeze.add_argument("--document", action="append", default=[], help="local source document; repeat as needed")
    freeze.add_argument("--store", required=True, help="secure local directory for immutable case/baseline records")

    evaluate = sub.add_parser("evaluate", help="evaluate a normalized case JSON")
    evaluate.add_argument("--case", required=True, help="normalized case JSON")
    evaluate.add_argument("--evidence", help="evidence JSON array")
    evaluate.add_argument("--document", action="append", default=[], help="local source document; repeat as needed")
    evaluate.add_argument("--json", dest="json_out", required=True)
    evaluate.add_argument("--md", dest="md_out", required=True)
    evaluate.add_argument("--store", help="same local store used by freeze; verifies baseline and saves immutable evaluation")

    args = parser.parse_args(argv)
    if args.command == "freeze":
        case = _prepare_case(args.case, args.evidence, args.document)
        baseline = build_baseline(case)
        case["input_baseline_id"] = baseline["baseline_id"]
        repository = JsonRepository(args.store)
        repository.put_immutable("cases", f"{case['case_id']}-v{case['case_version']}", case)
        repository.put_immutable("baselines", baseline["baseline_id"], baseline)
        Path(args.case_out).write_text(json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"case_id": case["case_id"], "case_version": case["case_version"],
                          "input_baseline_id": baseline["baseline_id"],
                          "snapshot_hash": baseline["snapshot_hash"]},
                         ensure_ascii=False, indent=2))
        return 0

    if args.command == "evaluate":
        case = _prepare_case(args.case, args.evidence, args.document)
        registry = ROOT / "data/legal/registry.json"
        manifest = ROOT / "data/source-manifest.json"
        repository = JsonRepository(args.store) if args.store else None
        snapshot = evaluate_case(case, str(registry), str(manifest),
                                 case.get("evidence", []), repository)
        Path(args.json_out).write_text(render_json(snapshot), encoding="utf-8")
        Path(args.md_out).write_text(render_markdown(snapshot), encoding="utf-8")
        print(json.dumps({"evaluation_id": snapshot["evaluation_id"],
                          "release_status": snapshot["release_status"],
                          "quality_gate": snapshot["quality_gate"]["status"],
                          "baseline_valid": snapshot["baseline_valid"],
                          "final_legal_conclusion_allowed": snapshot["final_legal_conclusion_allowed"]},
                         ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
