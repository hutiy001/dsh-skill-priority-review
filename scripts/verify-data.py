#!/usr/bin/env python3
"""Validate bundled classification data and legal rule registry governance gates."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets/priority-review"))
from governance.data_registry import DataRegistry
from governance.rule_registry import RuleRegistry, RuleRegistryError

manifest_path = ROOT / "assets/priority-review/data/source-manifest.json"
registry_path = ROOT / "assets/priority-review/data/legal/registry.json"
try:
    result = DataRegistry(str(manifest_path)).validate()
    registry_data = json.loads(registry_path.read_text(encoding="utf-8"))
    if registry_data.get("schema_version") not in ("1.0", "1.1"):
        raise ValueError("unsupported legal registry schema")
    if len(registry_data.get("rule_sets", [])) != 2:
        raise ValueError("expected exactly two historical/current rule sets")
    for item in registry_data["rule_sets"]:
        if item.get("source_verification") != "verified" or not item.get("source_url"):
            raise ValueError(f"legal source is not verified: {item.get('rule_set_id')}")
        if item.get("status") == "active" and item.get("rule_authoring_status") != "reviewed":
            raise ValueError(f"unreviewed rule set cannot be active: {item.get('rule_set_id')}")
    # No rule set should be active until legal review has been recorded.
    registry = RuleRegistry(str(registry_path))
    try:
        registry.select("2027-01-01", "invention")
    except RuleRegistryError:
        pass
    else:
        raise ValueError("unreviewed legal rules were unexpectedly activated")
    expected = {"CN-GREEN-TECH-2023": 201,
                "CN-STRATEGIC-EMERGING-2021": 388,
                "CN-KEY-DIGITAL-2023": 584}
    actual = {item["dataset_id"]: item["entry_count"] for item in result["datasets"]}
    if actual != expected:
        raise ValueError(f"bundled dataset counts changed: {actual}")
    if result.get("ipc_currency", {}).get("current_cnipa_ipc") != "IPC 2027.01":
        raise ValueError("current IPC edition metadata is stale")
    strategic = next(item for item in result["datasets"] if item["dataset_id"] == "CN-STRATEGIC-EMERGING-2021")
    if strategic.get("ipc_base") != "IPC 2020.01":
        raise ValueError("strategic table IPC baseline remains 2020.01 but is flagged for source conflict review")
    print("DATA VALIDATION: PASS")
    print("LEGAL SOURCE GOVERNANCE: PASS (official sources verified; rule sets remain inactive pending legal sign-off)")
    print("DATASET RECONCILIATION: PENDING (provisional matching only)")
    print(json.dumps(result, ensure_ascii=False, indent=2))
except Exception as exc:
    print(f"DATA VALIDATION: FAIL: {exc}", file=sys.stderr)
    raise SystemExit(1)
