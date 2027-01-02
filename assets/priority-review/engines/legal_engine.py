"""Versioned, explainable legal-rule pre-analysis.

The interpreter never promotes an AI-authored rule set to a legal determination.
Source-verified but unreviewed rule sets may be used only for provisional
pre-analysis; final selection requires status=active and legal review complete.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional
from governance.rule_registry import RuleRegistry, RuleRegistryError


TRUSTED_FACT_STATES = {"user_confirmed", "reviewer_verified"}
FACT_KEYS = {
    "case_type", "substantive_exam", "first_action_issued",
    "pre_review_fast_track", "bilateral_multilateral_track",
    "claimed_grounds", "divisional_parent_accelerated",
    "same_day_utility_same_invention", "already_accelerated_same_procedure",
    "clearly_no_grant_prospect", "right_holder_count",
    "all_right_holders_consented", "electronic_filing_compliant",
    "recommended", "recommendation_reason_provided", "request_submission_date",
    "relevant_party_count", "requester_role", "request_reason_provided",
    "all_invalidation_requesters_consented", "all_patentees_consented",
    "false_material_submitted", "integrity_violation_recognized_within_one_year",
}


def _fact_value(facts: Dict[str, Any], key: str):
    item = facts.get(key)
    if isinstance(item, dict) and "value" in item:
        if item.get("verification_status") not in TRUSTED_FACT_STATES:
            return None, "UNKNOWN"
        return item["value"], "KNOWN"
    return None, "UNKNOWN"


def _condition(condition: Dict[str, Any], facts: Dict[str, Any], severity: str = "") -> Dict[str, Any]:
    key = condition.get("fact")
    if not key:
        return {"status": "UNKNOWN", "reason": "condition has no fact key"}
    value, state = _fact_value(facts, key)
    if state != "KNOWN":
        return {"status": "UNKNOWN", "reason": f"fact {key} is missing or not confirmed"}
    op, expected = condition.get("operator", "equals"), condition.get("value")
    try:
        if op == "equals":
            matched = value == expected
        elif op == "not_equals":
            matched = value != expected
        elif op == "in":
            matched = value in expected
        elif op == "contains":
            matched = expected in value
        elif op == "truthy":
            matched = bool(value)
        elif op == "exists":
            matched = value is not None
        else:
            return {"status": "UNKNOWN", "reason": f"unsupported operator: {op}"}
    except (TypeError, ValueError):
        return {"status": "UNKNOWN", "reason": f"invalid operand for {op}"}
    status = "PASS" if matched else "FAIL"
    if not matched and severity == "scope":
        status = "NOT_APPLICABLE"
    return {"status": status, "reason": f"{key} {op} {expected!r}"}


def _applies(rule: Dict[str, Any], facts: Dict[str, Any]) -> str:
    group = rule.get("applies_when")
    if not group:
        return "YES"
    results = [_condition(item, facts)["status"] for item in group.get("all", [])]
    if "FAIL" in results:
        return "NO"
    if "UNKNOWN" in results:
        return "UNKNOWN"
    return "YES"


def _ground_list(facts: Dict[str, Any]) -> Optional[List[str]]:
    value, state = _fact_value(facts, "claimed_grounds")
    return list(value) if state == "KNOWN" and isinstance(value, list) else None


def _third_party_path(facts: Dict[str, Any]) -> Optional[bool]:
    """Return True only for the requester/ground combinations expressly authorized."""
    requester, requester_state = _fact_value(facts, "requester_role")
    if requester_state != "KNOWN":
        return None
    grounds = _ground_list(facts)
    if grounds is None:
        return None
    allowed = {
        "local_ip_office": {"A6_1", "A4_1"},
        "court": {"A6_1", "A4_1"},
        "arbitration_institution": {"A6_3"},
        "arbitration_mediation_org": {"A4_1"},
    }
    if requester not in allowed:
        return False
    return bool(set(grounds).intersection(allowed[requester]))


def _evaluate_rule(rule: Dict[str, Any], facts: Dict[str, Any],
                   evidence_items: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    applies = _applies(rule, facts)
    if applies == "NO":
        return {"status": "NOT_APPLICABLE", "reason": "rule applicability conditions are not met"}
    if applies == "UNKNOWN":
        return {"status": "UNKNOWN", "reason": "cannot determine whether this rule applies"}

    kind = rule.get("kind", "condition")
    if kind == "case_type":
        value, state = _fact_value(facts, "case_type")
        if state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case_type is missing or unconfirmed"}
        allowed = rule.get("allowed", [])
        return {"status": "PASS" if value in allowed else "FAIL",
                "reason": "case type is in scope" if value in allowed else "case type is outside the listed scope"}

    if kind == "ground":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case_type is unconfirmed"}
        if case_type not in rule.get("allowed_case_types", []):
            return {"status": "NOT_APPLICABLE", "reason": "ground does not apply to this case pathway"}
        grounds = _ground_list(facts)
        if grounds is None:
            return {"status": "UNKNOWN", "reason": "claimed_grounds is missing or unconfirmed"}
        if rule.get("ground_id") not in grounds:
            return {"status": "NOT_APPLICABLE", "reason": "ground not claimed"}
        return {"status": "HUMAN_REVIEW",
                "reason": "statutory ground requires substantive assessment and linked evidence"}

    if kind == "human_review":
        return {"status": "HUMAN_REVIEW",
                "reason": "legal/technical merits cannot be determined by a deterministic rule"}

    if kind == "presumptive_exclusion":
        key = rule.get("risk_fact")
        value, state = _fact_value(facts, key)
        if state != "KNOWN":
            return {"status": "UNKNOWN", "reason": f"risk fact {key} is missing or unconfirmed"}
        return {"status": "RISK" if value is True else "PASS",
                "reason": "Article wording is 'generally not granted'; a positive trigger requires case-specific human review" if value is True else "no presumptive adverse trigger identified"}

    if kind == "conditional_consent":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case type is unconfirmed"}
        if rule.get("allowed_case_types") and case_type not in rule["allowed_case_types"]:
            return {"status": "NOT_APPLICABLE", "reason": "consent rule does not apply to this case pathway"}
        grounds = _ground_list(facts)
        if rule.get("required_for_grounds") and (grounds is None or not set(grounds).intersection(rule["required_for_grounds"])):
            return {"status": "NOT_APPLICABLE", "reason": "consent rule does not apply to the selected statutory ground"}
        third_party = _third_party_path(facts) if case_type == "invalidation" else False
        if third_party is None and case_type == "invalidation":
            return {"status": "UNKNOWN", "reason": "requester role or claimed ground is unconfirmed"}
        requester, requester_state = _fact_value(facts, "requester_role")
        if third_party is True:
            return {"status": "NOT_APPLICABLE", "reason": "authorized third-party requester is exempt from party consent"}
        if requester_state == "KNOWN" and requester in ("local_ip_office", "court", "arbitration_institution", "arbitration_mediation_org"):
            return {"status": "FAIL", "reason": "this institution cannot request the selected statutory ground"}
        count, count_state = _fact_value(facts, rule.get("count_fact"))
        if count_state != "KNOWN" or not isinstance(count, int) or count < 1:
            return {"status": "UNKNOWN", "reason": "right-holder count is missing or invalid"}
        if count <= 1:
            return {"status": "NOT_APPLICABLE", "reason": "single right holder"}
        consent, consent_state = _fact_value(facts, rule.get("consent_fact"))
        if consent_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "all-right-holder consent is unconfirmed"}
        return {"status": "PASS" if consent is True else "FAIL",
                "reason": "all right holders consented" if consent is True else "not all right holders consented"}

    if kind == "invalidation_consent":
        all_requesters, requesters_state = _fact_value(facts, "all_invalidation_requesters_consented")
        all_patentees, patentees_state = _fact_value(facts, "all_patentees_consented")
        third_party = _third_party_path(facts)
        if third_party is True:
            return {"status": "NOT_APPLICABLE", "reason": "authorized institution submits the request under the separate third-party pathway"}
        requester, requester_state = _fact_value(facts, "requester_role")
        if requester_state == "KNOWN" and requester in ("local_ip_office", "court", "arbitration_institution", "arbitration_mediation_org"):
            return {"status": "FAIL", "reason": "this institution is not authorized to request the selected statutory ground"}
        if requesters_state == "KNOWN" and all_requesters is True:
            return {"status": "PASS", "reason": "all invalidation requesters consented"}
        if patentees_state == "KNOWN" and all_patentees is True:
            return {"status": "PASS", "reason": "all patent holders consented"}
        if requesters_state == "KNOWN" and patentees_state == "KNOWN":
            return {"status": "FAIL", "reason": "neither all invalidation requesters nor all patent holders consented"}
        return {"status": "UNKNOWN", "reason": "all invalidation requester consent / all patent-holder consent is unconfirmed"}

    if kind == "conditional_electronic":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case type is unconfirmed"}
        if case_type not in rule.get("allowed_case_types", []):
            return {"status": "NOT_APPLICABLE", "reason": "electronic-filing clause does not apply to this case pathway"}
        return _evaluate_rule({"condition": {"fact": "electronic_filing_compliant", "operator": "equals", "value": True}}, facts, evidence_items)

    if kind == "evidence_required":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case type is unconfirmed"}
        if case_type not in rule.get("allowed_case_types", []):
            return {"status": "NOT_APPLICABLE", "reason": "evidence clause does not apply to this case pathway"}
        if case_type == "invalidation":
            third_party = _third_party_path(facts)
            if third_party is None:
                return {"status": "UNKNOWN", "reason": "invalidation requester role or ground is unconfirmed"}
            if third_party is True:
                return {"status": "NOT_APPLICABLE", "reason": "third-party requester follows the separate request-form/reason pathway"}
            requester, requester_state = _fact_value(facts, "requester_role")
            if requester_state == "KNOWN" and requester in ("local_ip_office", "court", "arbitration_institution", "arbitration_mediation_org"):
                return {"status": "FAIL", "reason": "this institution is not authorized to request the selected statutory ground"}
        grounds = _ground_list(facts)
        if not grounds:
            return {"status": "UNKNOWN", "reason": "claimed grounds are missing"}
        missing = []
        pending = []
        for required_type in rule.get("required_evidence", []):
            candidates = [item for item in evidence_items
                          if item.get("evidence_type") == required_type]
            if not candidates:
                missing.append(required_type)
                continue
            verified = []
            for item in candidates:
                source_ok = bool(item.get("source_document_id")) and str(item.get("source_hash", "")).startswith("sha256:")
                location = item.get("source_location") or {}
                located = bool(location.get("page") or location.get("locator"))
                accepted = (item.get("extraction_status") == "extracted"
                            and item.get("authenticity_status") == "verified"
                            and item.get("relevance_status") == "relevant"
                            and item.get("review_status") == "accepted"
                            and source_ok and located)
                if accepted:
                    verified.append(item)
            if not verified:
                pending.append(required_type)
        if missing:
            return {"status": "INSUFFICIENT", "reason": "missing evidence types: " + ", ".join(missing)}
        if pending:
            return {"status": "UNKNOWN", "reason": "evidence exists but is not fully verified/accepted: " + ", ".join(pending)}
        return {"status": "HUMAN_REVIEW",
                "reason": "required evidence objects passed technical provenance checks; legal relevance and sufficiency still require human review"}

    if kind == "recommendation":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case type is unconfirmed"}
        if case_type not in rule.get("allowed_case_types", []):
            return {"status": "NOT_APPLICABLE", "reason": "recommendation clause does not apply to this case pathway"}
        requester, requester_state = _fact_value(facts, "requester_role")
        if case_type == "invalidation" and requester_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "invalidation requester role is unconfirmed"}
        if case_type == "invalidation" and requester_state == "KNOWN" and requester in ("local_ip_office", "court", "arbitration_institution", "arbitration_mediation_org"):
            return {"status": "NOT_APPLICABLE", "reason": "third-party requester pathway uses Article 11(3), not party recommendation"}
        if rule.get("exempt_if_fact_true"):
            exempt, exempt_state = _fact_value(facts, rule["exempt_if_fact_true"])
            allowed_exempt_types = rule.get("exempt_if_fact_true_for_case_types")
            if (exempt_state == "KNOWN" and exempt is True and
                    (not allowed_exempt_types or case_type in allowed_exempt_types)):
                return {"status": "NOT_APPLICABLE", "reason": "statutory exception applies"}
        grounds = _ground_list(facts)
        if grounds is None:
            return {"status": "UNKNOWN", "reason": "claimed grounds are missing"}
        if rule.get("exempt_if_grounds_exact") and set(grounds) == set(rule["exempt_if_grounds_exact"]):
            return {"status": "NOT_APPLICABLE", "reason": "statutory exception applies"}
        recommended, state = _fact_value(facts, "recommended")
        if state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "recommendation status is unconfirmed"}
        return {"status": "PASS" if recommended is True else "FAIL",
                "reason": "recommendation confirmed" if recommended is True else "required recommendation is absent"}

    if kind == "recommendation_reason":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case type is unconfirmed"}
        if case_type == "invalidation":
            third_party = _third_party_path(facts)
            if third_party is True:
                return {"status": "NOT_APPLICABLE", "reason": "third-party request does not use the party recommendation route"}
            if third_party is None:
                return {"status": "UNKNOWN", "reason": "invalidation requester pathway is unconfirmed"}
        grounds = _ground_list(facts)
        if grounds is None:
            return {"status": "UNKNOWN", "reason": "claimed grounds are unconfirmed"}
        if case_type in ("invention", "utility_model", "design") and set(grounds) == {"A5_4"}:
            return {"status": "NOT_APPLICABLE", "reason": "Article 11(1) recommendation exception applies"}
        recommended, recommended_state = _fact_value(facts, "recommended")
        if recommended_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "recommendation status is unconfirmed"}
        if recommended is not True:
            return {"status": "NOT_APPLICABLE", "reason": "no recommendation was submitted; the recommendation requirement is reported separately"}
        reason, reason_state = _fact_value(facts, "recommendation_reason_provided")
        if reason_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "recommendation rationale is unconfirmed"}
        return {"status": "PASS" if reason is True else "FAIL",
                "reason": "recommendation rationale confirmed" if reason is True else "recommendation lacks an explanation of reasons"}

    if kind == "third_party_request":
        case_type, case_state = _fact_value(facts, "case_type")
        if case_state != "KNOWN":
            return {"status": "UNKNOWN", "reason": "case type is unconfirmed"}
        if case_type != "invalidation":
            return {"status": "NOT_APPLICABLE", "reason": "third-party request rule applies only to invalidation cases"}
        third_party = _third_party_path(facts)
        if third_party is None:
            return {"status": "UNKNOWN", "reason": "requester role or statutory ground is unconfirmed"}
        if third_party is False:
            requester, state = _fact_value(facts, "requester_role")
            if requester in ("local_ip_office", "court", "arbitration_institution", "arbitration_mediation_org"):
                return {"status": "FAIL", "reason": "institution is not authorized to request the selected invalidation ground"}
            return {"status": "NOT_APPLICABLE", "reason": "party-initiated request pathway selected"}
        explanation, exp_state = _fact_value(facts, "request_reason_provided")
        return {"status": "PASS" if exp_state == "KNOWN" and explanation is True else "UNKNOWN",
                "reason": "third-party request must include a statement of reasons"}

    if kind in ("deadline_reference", "termination_reference"):
        return {"status": "INFORMATIONAL",
                "reason": "reference only; check actual notice, service date and case procedural history"}

    if kind == "conditional_bar":
        return _condition(rule.get("condition", {}), facts, rule.get("severity", ""))

    return _condition(rule.get("condition", {}), facts, rule.get("severity", ""))


def evaluate(request_date: str, case_type: str, facts: Dict[str, Any],
             registry_path: str, evidence_items: Optional[Iterable[Dict[str, Any]]] = None,
             preview: bool = True) -> Dict[str, Any]:
    """Evaluate source-verified rules; preview stays provisional until legal sign-off."""
    try:
        registry = RuleRegistry(registry_path)
        selected = registry.select_for_preview(request_date, case_type) if preview else registry.select(request_date, case_type)
    except (RuleRegistryError, KeyError, ValueError) as exc:
        return {"status": "UNKNOWN", "rule_set_id": None, "findings": [],
                "warnings": [str(exc)], "final_legal_conclusion_allowed": False}

    items = list(evidence_items or [])
    findings = []
    for rule in selected.get("rules", []):
        finding = _evaluate_rule(rule, facts, items)
        findings.append({"rule_id": rule.get("rule_id"), "article": rule.get("article"),
                         "title": rule.get("title"), "kind": rule.get("kind", "condition"),
                         **finding, "source_id": rule.get("source_id")})

    statuses = {item["status"] for item in findings}
    scope_exclusion = any(
        rule.get("severity") == "scope" and finding.get("status") == "NOT_APPLICABLE"
        for rule, finding in zip(selected.get("rules", []), findings)
    )
    if scope_exclusion:
        preliminary = "NOT_APPLICABLE"
    elif "FAIL" in statuses:
        preliminary = "FAIL"
    elif "INSUFFICIENT" in statuses:
        preliminary = "INSUFFICIENT"
    elif "RISK" in statuses or "HUMAN_REVIEW" in statuses:
        preliminary = "HUMAN_REVIEW"
    elif "UNKNOWN" in statuses:
        preliminary = "UNKNOWN"
    else:
        preliminary = "NO_BLOCKER_IDENTIFIED"

    legally_reviewed = selected.get("status") == "active" and selected.get("rule_authoring_status") == "reviewed"
    return {
        "status": preliminary if legally_reviewed else "PROVISIONAL_" + preliminary,
        "preliminary_status": preliminary,
        "rule_set_id": selected["rule_set_id"],
        "source_url": selected.get("source_url"),
        "source_verification": selected.get("source_verification"),
        "rule_authoring_status": selected.get("rule_authoring_status"),
        "final_legal_conclusion_allowed": legally_reviewed,
        "findings": findings,
        "warnings": [] if legally_reviewed else [
            "官方规章来源已核验，但结构化规则尚未完成专利法律专业人员审核；本结果仅供预分析，不是法律结论。"
        ],
    }
