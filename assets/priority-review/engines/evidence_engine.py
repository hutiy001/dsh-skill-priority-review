"""Evidence object validation; text assertions never count as evidence."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List


_HASH_RE = re.compile(r"^sha256:[a-f0-9]{64}$")


def assess_ground(ground_id: str, required_types: Iterable[str],
                  evidence_items: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    required = set(required_types)
    items = [item for item in evidence_items if ground_id in item.get("supports_ground_ids", [])]
    matching = [item for item in items if item.get("evidence_type") in required]
    if not required:
        return {"status": "UNKNOWN", "ground_id": ground_id,
                "reason": "no verified rule-defined evidence requirements supplied",
                "evidence_ids": []}
    if not matching:
        return {"status": "INSUFFICIENT", "ground_id": ground_id,
                "reason": "no evidence object of a required type is linked to this ground",
                "evidence_ids": []}
    accepted: List[str] = []
    pending: List[str] = []
    rejected: List[str] = []
    for item in matching:
        valid_source = bool(item.get("source_document_id")) and bool(_HASH_RE.fullmatch(item.get("source_hash", "")))
        located = bool(item.get("source_location")) and bool(item["source_location"].get("page") or item["source_location"].get("locator"))
        verified = (item.get("extraction_status") == "extracted"
                    and item.get("authenticity_status") == "verified"
                    and item.get("relevance_status") == "relevant"
                    and item.get("review_status") == "accepted"
                    and valid_source and located)
        if verified:
            accepted.append(item.get("evidence_id", ""))
        elif item.get("review_status") == "rejected" or item.get("relevance_status") == "irrelevant":
            rejected.append(item.get("evidence_id", ""))
        else:
            pending.append(item.get("evidence_id", ""))
    if accepted:
        status = "SUFFICIENT"
        reason = "at least one required evidence object passed source, location and review checks"
    elif pending:
        status = "UNKNOWN"
        reason = "linked evidence exists but is incomplete, unverified or awaiting review"
    else:
        status = "INSUFFICIENT"
        reason = "linked evidence was rejected or is irrelevant"
    return {"status": status, "ground_id": ground_id, "reason": reason,
            "evidence_ids": accepted + pending + rejected,
            "accepted_ids": accepted, "pending_ids": pending, "rejected_ids": rejected}
