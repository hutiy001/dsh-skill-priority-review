"""End-to-end V2 case evaluation orchestration."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from core.contracts import canonical_hash, utc_now
from core.case_manager import build_baseline
from engines.legal_engine import evaluate as evaluate_legal
from engines.classification_engine import evaluate as evaluate_classification
from engines.evidence_engine import assess_ground
from engines.arbitration_engine import arbitrate
from quality.quality_gate import evaluate_gates
from storage.json_repository import JsonRepository, RepositoryError


def _facts_map(case: Dict[str, Any]) -> Dict[str, Any]:
    facts = case.get("facts", {})
    if isinstance(facts, dict):
        return facts
    result = {}
    for item in facts if isinstance(facts, list) else []:
        if isinstance(item, dict) and item.get("fact_key"):
            result[item["fact_key"]] = {
                "value": item.get("value"),
                "verification_status": item.get("verification_status", "unverified"),
                "source_document_id": item.get("source_document_id"),
                "source_location": item.get("source_location"),
            }
    result.setdefault("case_type", {"value": case.get("case_type"), "verification_status": "user_confirmed"})
    return result


def evaluate_case(case: Dict[str, Any], registry_path: str, manifest_path: str,
                  evidence_items: Optional[Iterable[Dict[str, Any]]] = None,
                  repository: Optional[JsonRepository] = None) -> Dict[str, Any]:
    required = ("case_id", "case_version", "case_type", "request_date")
    missing = [key for key in required if not case.get(key)]
    if missing:
        raise ValueError("case missing required fields: " + ", ".join(missing))
    evidence = list(case.get("evidence", [])) if evidence_items is None else list(evidence_items)
    baseline_case = dict(case)
    baseline_case["evidence"] = evidence
    expected_baseline = build_baseline(baseline_case)
    expected_baseline_id = expected_baseline["baseline_id"]
    supplied_baseline_id = case.get("input_baseline_id")
    baseline_hash_matches = bool(supplied_baseline_id) and supplied_baseline_id == expected_baseline_id
    if supplied_baseline_id and not baseline_hash_matches:
        raise ValueError("input_baseline_id does not match the current case inputs; create a new immutable baseline")
    baseline_persisted = False
    if baseline_hash_matches and repository is not None:
        try:
            stored_baseline = repository.get("baselines", supplied_baseline_id)
            baseline_persisted = (stored_baseline.get("snapshot_hash") == expected_baseline["snapshot_hash"])
        except FileNotFoundError:
            baseline_persisted = False
    baseline_valid = baseline_hash_matches and baseline_persisted
    facts = _facts_map(case)
    facts.setdefault("case_type", {"value": case["case_type"], "verification_status": "user_confirmed"})
    facts.setdefault("claimed_grounds", {"value": case.get("claimed_grounds", []),
                                          "verification_status": "user_confirmed"})
    legal = evaluate_legal(case["request_date"], case["case_type"], facts,
                           registry_path, evidence, preview=True)
    classification = evaluate_classification(case.get("ipc_codes", []),
                                               case.get("patent_text", ""), manifest_path,
                                               case.get("ipc_version", "IPC 2027.01"))
    grounds = case.get("claimed_grounds", [])
    guides_path = Path(manifest_path).parent / "legal" / "evidence-guides.json"
    evidence_guides = json.loads(guides_path.read_text(encoding="utf-8")) if guides_path.is_file() else {"grounds": {}}
    evidence_results = []
    for ground in grounds:
        explicit = case.get("required_evidence_by_ground", {}).get(ground)
        suggested = evidence_guides.get("grounds", {}).get(ground, {}).get("suggested_types", [])
        required_types = explicit if explicit is not None else suggested
        evidence_result = assess_ground(ground, required_types, evidence)
        evidence_result["requirement_basis"] = "case_explicit" if explicit is not None else "non_binding_evidence_guide"
        evidence_results.append(evidence_result)

    legal_result = {"engine": "legal", "status": legal.get("preliminary_status", legal["status"]),
                    "findings": legal.get("findings", []),
                    "provenance": {"rule_set_id": legal.get("rule_set_id"),
                                   "source_url": legal.get("source_url")}}
    classification_result = {"engine": "classification",
                              "status": "HUMAN_REVIEW" if classification["status"] != "MATCHED_REVIEWED" else "PASS",
                              "findings": [{"claim_id": h.get("table") + ":" + h.get("code"),
                                            "status": "HUMAN_REVIEW", "grade": h.get("grade")}
                                           for h in classification.get("hits", [])],
                              "provenance": classification["data_provenance"]}
    evidence_engine_result = {"engine": "evidence",
                              "status": "HUMAN_REVIEW" if any(x["status"] != "SUFFICIENT" for x in evidence_results) else "PASS",
                              "findings": [{"claim_id": x["ground_id"], "status": x["status"],
                                            "detail": x["reason"]} for x in evidence_results]}
    arbitration = arbitrate([legal_result, classification_result, evidence_engine_result])

    documents = case.get("documents", [])
    documents_valid = bool(documents) and all(
        bool(item.get("document_id")) and
        str(item.get("source_hash", "")).startswith("sha256:") and
        item.get("extraction_status") == "extracted"
        for item in documents
    )
    document_checks = [{"status": "PASS" if documents_valid else "UNKNOWN",
                        "detail": "all linked documents have IDs, SHA-256 hashes and extraction status" if documents_valid
                                  else "documents are absent or lack verified source identity/extraction metadata"}]
    fact_checks = [{"status": "PASS" if baseline_valid else "UNKNOWN",
                    "detail": "input baseline hash matches the current case inputs" if baseline_valid else "input baseline is not frozen"}]
    legal_checks = [{"status": "PASS" if legal.get("source_verification") == "verified" else "UNKNOWN",
                     "detail": "official rule source verified" if legal.get("source_verification") == "verified" else "official source not verified"}]
    if not legal.get("final_legal_conclusion_allowed"):
        legal_checks.append({"status": "HUMAN_REVIEW", "detail": "rule authoring not legally reviewed/activated"})
    classification_checks = [{"status": "PASS" if classification["status"] == "MATCHED_REVIEWED" else "HUMAN_REVIEW",
                               "detail": classification["status"]}]
    evidence_checks = [{"status": "PASS" if evidence_results and all(x["status"] == "SUFFICIENT" for x in evidence_results)
                        else "HUMAN_REVIEW", "detail": "evidence requires reviewer sign-off"}]
    consistency_checks = [{"status": "PASS" if arbitration["status"] == "NO_CONFLICT" else "HUMAN_REVIEW",
                           "detail": arbitration["status"]}]
    quality = evaluate_gates({
        "G1_DOCUMENT": document_checks, "G2_FACT_BASELINE": fact_checks,
        "G3_LEGAL_SOURCE": legal_checks, "G4_CLASSIFICATION": classification_checks,
        "G5_EVIDENCE": evidence_checks, "G6_CONSISTENCY": consistency_checks,
    })
    evaluation_payload = {
        "case_id": case["case_id"], "case_version": case["case_version"],
        "input_baseline_id": case.get("input_baseline_id"),
        "baseline_valid": baseline_valid,
        "legal": legal, "classification": classification,
        "evidence": evidence_results, "arbitration": arbitration,
        "quality_gate": quality,
    }
    snapshot = {
        "evaluation_id": canonical_hash(evaluation_payload).split(":", 1)[1][:24],
        "created_at": utc_now(),
        "case_id": case["case_id"], "case_version": case["case_version"],
        "request_date": case["request_date"], "case_type": case["case_type"],
        "input_baseline_id": case.get("input_baseline_id"),
        "baseline_valid": baseline_valid,
        "legal": legal, "classification": classification,
        "evidence": evidence_results, "arbitration": arbitration,
        "quality_gate": quality,
        "release_status": "READY_FOR_HUMAN_REVIEW" if quality["status"] != "PASS" else "TECHNICAL_GATES_PASSED",
        "final_legal_conclusion_allowed": legal.get("final_legal_conclusion_allowed", False),
        "limitations": [
            "This is a decision-support pre-analysis, not an official CNIPA decision or legal opinion.",
            "The legal rule set remains inactive pending qualified legal review.",
            "Classification datasets remain provisional pending full row reconciliation and IPC-version concordance.",
            "Human review is required for technical merits, innovation value, transfer prospects and evidence sufficiency.",
        ],
    }
    if repository is None:
        return snapshot
    return _persist_evaluation(repository, snapshot)


def _persist_evaluation(repository: JsonRepository, snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Idempotent immutable persistence for deterministic re-evaluation.

    ``evaluation_id`` is a content hash of the deterministic payload, so a
    repeated evaluation of the same frozen baseline must return the stored
    record (including its original ``created_at``) instead of crashing on the
    immutable write. A hash collision with different content is a hard error.
    """
    evaluation_id = snapshot["evaluation_id"]
    try:
        repository.put_immutable("evaluations", evaluation_id, snapshot)
        return snapshot
    except RepositoryError:
        pass
    stored = repository.get("evaluations", evaluation_id)
    deterministic_fields = set(snapshot) - {"created_at"}
    if any(stored.get(key) != snapshot.get(key) for key in deterministic_fields):
        raise ValueError("evaluation id collision: stored snapshot differs from computed result")
    return stored
