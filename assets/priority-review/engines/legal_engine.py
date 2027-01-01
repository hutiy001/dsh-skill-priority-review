"""Deterministic, data-driven legal rule evaluation."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List
from governance.rule_registry import RuleRegistry, RuleRegistryError


TRUSTED_FACT_STATES = {"user_confirmed", "reviewer_verified"}


def _fact_value(facts: Dict[str, Any], key: str):
    item = facts.get(key)
    if isinstance(item, dict) and "value" in item:
        if item.get("verification_status") not in TRUSTED_FACT_STATES:
            return None, "UNKNOWN"
        return item["value"], "KNOWN"
    # Bare scalar facts are deliberately not trusted for legal decisions.
    return None, "UNKNOWN"


def _evaluate_condition(condition: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    key = condition.get("fact")
    if not key:
        return {"rule_status": "UNKNOWN", "reason": "condition has no fact key"}
    value, state = _fact_value(facts, key)
    if state != "KNOWN":
        return {"rule_status": "UNKNOWN", "reason": f"fact {key} is missing or unverified"}
    op, expected = condition.get("operator", "equals"), condition.get("value")
    checks = {
        "equals": lambda: value == expected,
        "not_equals": lambda: value != expected,
        "in": lambda: value in expected,
        "truthy": lambda: bool(value),
        "exists": lambda: value is not None,
    }
    if op not in checks:
        return {"rule_status": "UNKNOWN", "reason": f"unsupported condition operator: {op}"}
    try:
        matched = checks[op]()
    except (TypeError, ValueError):
        return {"rule_status": "UNKNOWN", "reason": f"invalid condition value for {op}"}
    return {"rule_status": "PASS" if matched else "FAIL",
            "reason": f"fact {key} {op} expected value"}


def evaluate(request_date: str, case_type: str, facts: Dict[str, Any],
             registry_path: str) -> Dict[str, Any]:
    """Select one verified rule set and evaluate its declarative conditions.

    Rule sets with no implemented rules remain UNKNOWN. This is intentional:
    source verification and rule authoring are separate release requirements.
    """
    try:
        selected = RuleRegistry(registry_path).select(request_date, case_type)
    except (RuleRegistryError, KeyError, ValueError) as exc:
        return {"status": "UNKNOWN", "rule_set_id": None, "findings": [],
                "warnings": [str(exc)]}
    rules = selected.get("rules", [])
    if not rules:
        return {"status": "UNKNOWN", "rule_set_id": selected["rule_set_id"],
                "findings": [], "warnings": ["verified rule set contains no executable rules"]}
    findings: List[Dict[str, Any]] = []
    for rule in rules:
        condition = rule.get("condition", {})
        result = _evaluate_condition(condition, facts)
        findings.append({"rule_id": rule.get("rule_id"), "article": rule.get("article"),
                         "status": result["rule_status"], "reason": result["reason"],
                         "source_id": rule.get("source_id")})
    statuses = {item["status"] for item in findings}
    overall = "FAIL" if "FAIL" in statuses else ("UNKNOWN" if "UNKNOWN" in statuses else "PASS")
    return {"status": overall, "rule_set_id": selected["rule_set_id"],
            "findings": findings, "warnings": []}
