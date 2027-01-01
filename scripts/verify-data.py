#!/usr/bin/env python3
"""Validate dataset manifest, entry counts and legal registry structure."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets/priority-review"))
from governance.data_registry import DataRegistry

manifest = ROOT / "assets/priority-review/data/source-manifest.json"
registry = ROOT / "assets/priority-review/data/legal/registry.json"
try:
    result = DataRegistry(str(manifest)).validate()
    rules = json.loads(registry.read_text(encoding="utf-8"))
    assert rules.get("schema_version") == "1.0"
    assert all(item.get("status") != "active" or item.get("source_verification") == "verified"
               for item in rules.get("rule_sets", []))
    print("DATA VALIDATION: PASS")
    print(json.dumps(result, ensure_ascii=False, indent=2))
except Exception as exc:
    print(f"DATA VALIDATION: FAIL: {exc}", file=sys.stderr)
    raise SystemExit(1)
