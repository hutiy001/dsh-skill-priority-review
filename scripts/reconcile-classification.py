#!/usr/bin/env python3
"""Exact row-level comparison of normalized official and bundled table extracts.

The official source must first be converted by a human-reviewed parser to a
JSON array matching classification-row.schema.json. This script never marks
a dataset reviewed automatically; it produces a discrepancy report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "assets/priority-review/data"


def canonical(row):
    return {
        "code": str(row.get("code", "")).strip(),
        "name": " ".join(str(row.get("name", "")).split()),
        "ipc": " ".join(str(row.get("ipc", row.get("ipc_expression", ""))).split()),
        "keywords": " ".join(str(row.get("keywords", "")).split()),
        "page": row.get("page"),
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", required=True, choices=("green", "strategic", "digital"))
    parser.add_argument("--official", required=True, help="normalized official row JSON array")
    parser.add_argument("--out", default="classification-reconciliation.json")
    args = parser.parse_args(argv)

    local_path = DATA / (args.table + ".json")
    official_path = Path(args.official)
    local = json.loads(local_path.read_text(encoding="utf-8"))
    official = json.loads(official_path.read_text(encoding="utf-8"))
    if not isinstance(official, list):
        raise SystemExit("official input must be a JSON array")
    local_rows = [canonical(x) for x in local.get("entries", [])]
    official_rows = [canonical(x) for x in official]

    # Multiset matching preserves duplicate rows; a plain set would hide them.
    remaining = list(official_rows)
    matched = []
    missing_local = []
    for row in local_rows:
        try:
            index = remaining.index(row)
            matched.append(row)
            remaining.pop(index)
        except ValueError:
            missing_local.append(row)

    report = {
        "table": args.table,
        "local_source_sha256": hashlib.sha256(local_path.read_bytes()).hexdigest(),
        "official_extract_sha256": hashlib.sha256(official_path.read_bytes()).hexdigest(),
        "local_row_count": len(local_rows),
        "official_row_count": len(official_rows),
        "matched_exact_rows": len(matched),
        "local_rows_not_found_in_official": missing_local,
        "official_rows_missing_from_local": remaining,
        "exact_row_reconciliation": not missing_local and not remaining,
        "review_status": "pending_independent_human_review",
        "warning": "A clean exact comparison is not a reviewer sign-off. Confirm extraction fidelity, hierarchy headings, IPC expressions, exclusions, keyword semantics and source locators against the original attachment."
    }
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("table", "local_row_count", "official_row_count", "matched_exact_rows", "exact_row_reconciliation", "review_status")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
