"""Conservative, explainable release gates for evaluation snapshots."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


GATE_ORDER = ("G1_DOCUMENT", "G2_FACT_BASELINE", "G3_LEGAL_SOURCE",
              "G4_CLASSIFICATION", "G5_EVIDENCE", "G6_CONSISTENCY")


def evaluate_gates(checks: Dict[str, Iterable[Dict[str, Any]]]) -> Dict[str, Any]:
    """Evaluate explicit gate findings; missing gate evidence is UNKNOWN, never PASS."""
    results: List[Dict[str, Any]] = []
    blocked = False
    human = False
    for gate in GATE_ORDER:
        findings = list(checks.get(gate, []))
        if not findings:
            status = "UNKNOWN"
            blocked = True
            detail = "No check result supplied; gate cannot be assumed to pass."
        else:
            statuses = {str(x.get("status", "UNKNOWN")).upper() for x in findings}
            if "FAIL" in statuses or "BLOCKED" in statuses:
                status, blocked = "BLOCKED", True
                detail = "One or more blocking findings."
            elif "CONFLICTED" in statuses or "HUMAN_REVIEW" in statuses:
                status, human = "NEEDS_HUMAN_REVIEW", True
                detail = "Human review or conflict resolution is required."
            elif statuses == {"PASS"}:
                status, detail = "PASS", "All supplied checks passed."
            else:
                status, blocked = "UNKNOWN", True
                detail = "At least one finding is unknown or incomplete."
        results.append({"gate": gate, "status": status, "detail": detail, "findings": findings})
    overall = "BLOCKED" if blocked else ("NEEDS_HUMAN_REVIEW" if human else "PASS")
    return {"status": overall, "gates": results}
