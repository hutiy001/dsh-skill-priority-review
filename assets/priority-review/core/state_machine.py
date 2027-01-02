"""Explicit case workflow transitions with append-only transition records."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import re
from typing import Dict, List, Optional, Any


TRANSITIONS = {
    "CREATED": {"DOCUMENT_INGESTION"},
    "DOCUMENT_INGESTION": {"EXTRACTION_REVIEW", "NEEDS_INPUT"},
    "EXTRACTION_REVIEW": {"FACT_CONFIRMATION", "NEEDS_INPUT"},
    "FACT_CONFIRMATION": {"BASELINE_LOCKED", "NEEDS_INPUT"},
    "BASELINE_LOCKED": {"RULE_AND_CLASSIFICATION_CHECK"},
    "RULE_AND_CLASSIFICATION_CHECK": {"EVIDENCE_REVIEW", "NEEDS_INPUT", "HUMAN_REVIEW"},
    "EVIDENCE_REVIEW": {"AI_ASSISTED_ANALYSIS", "NEEDS_INPUT", "HUMAN_REVIEW"},
    "AI_ASSISTED_ANALYSIS": {"ARBITRATION"},
    "ARBITRATION": {"QUALITY_GATE", "HUMAN_REVIEW"},
    "QUALITY_GATE": {"EVALUATION_FROZEN", "NEEDS_INPUT", "HUMAN_REVIEW"},
    "NEEDS_INPUT": {"DOCUMENT_INGESTION", "EXTRACTION_REVIEW", "FACT_CONFIRMATION"},
    "HUMAN_REVIEW": {"FACT_CONFIRMATION", "QUALITY_GATE"},
    "EVALUATION_FROZEN": {"REPORT_GENERATED"},
    "REPORT_GENERATED": {"ARCHIVED"},
    "ARCHIVED": set(),
}


class InvalidTransition(ValueError):
    pass


_SAFE_CASE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _event_prefix(case_id: str) -> str:
    if _SAFE_CASE_ID.fullmatch(case_id) and ".." not in case_id and not case_id.endswith("."):
        return case_id
    return "u-" + hashlib.sha256(case_id.encode("utf-8")).hexdigest()[:32]


@dataclass
class CaseWorkflow:
    case_id: str
    state: str = "CREATED"
    repository: Optional[Any] = None

    def __post_init__(self):
        if self.state not in TRANSITIONS:
            raise InvalidTransition(f"unknown initial state: {self.state}")
        self.events: List[Dict[str, str]] = []

    def transition(self, target: str, actor: str, reason: str) -> Dict[str, str]:
        if target not in TRANSITIONS.get(self.state, set()):
            raise InvalidTransition(f"transition not allowed: {self.state} -> {target}")
        # Keep short, single-line operational metadata only; never log full patent text.
        safe_actor = "".join(ch for ch in str(actor) if ch not in "\r\n\t")[:64]
        safe_reason = "".join(ch for ch in str(reason) if ch not in "\r\n\t")[:200]
        event = {"case_id": self.case_id, "from_state": self.state,
                 "to_state": target, "actor": safe_actor, "reason": safe_reason,
                 "timestamp": datetime.now(timezone.utc).isoformat()}
        if self.repository is not None:
            prefix = _event_prefix(self.case_id)
            existing = (self.repository.count_objects("workflow-events", prefix + "-")
                        if hasattr(self.repository, "count_objects") else 0)
            event_id = f"{prefix}-{existing + len(self.events) + 1:06d}"
            self.repository.put_immutable("workflow-events", event_id, event)
        self.events.append(event)
        self.state = target
        return event
