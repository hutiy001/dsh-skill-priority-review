"""Arbitrate engine outputs without allowing AI to overwrite deterministic findings."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def arbitrate(results: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    items = list(results)
    by_key: Dict[str, List[Dict[str, Any]]] = {}
    for result in items:
        for finding in result.get("findings", []):
            key = finding.get("claim_id") or finding.get("rule_id") or finding.get("fact_id")
            if key:
                by_key.setdefault(str(key), []).append({"engine": result.get("engine"), **finding})

    conflicts = []
    for key, findings in by_key.items():
        statuses = {str(x.get("status", "UNKNOWN")).upper() for x in findings}
        if len(statuses) > 1:
            conflicts.append({"claim_id": key, "statuses": sorted(statuses),
                              "findings": findings,
                              "resolution": "UNRESOLVED_HUMAN_REVIEW"})

    # AI is advisory. Any attempted AI override is explicitly surfaced.
    for result in items:
        if str(result.get("engine", "")).lower() in ("ai", "ai_analysis", "ai_analyst"):
            if result.get("mutates_deterministic_result") is True:
                conflicts.append({"claim_id": "AI_OVERRIDE_ATTEMPT",
                                  "resolution": "BLOCKED",
                                  "findings": [{"engine": result.get("engine"),
                                                "detail": "AI output attempted to mutate a deterministic result."}]})
    return {"status": "NEEDS_HUMAN_REVIEW" if conflicts else "NO_CONFLICT",
            "conflicts": conflicts,
            "source_results": items}
