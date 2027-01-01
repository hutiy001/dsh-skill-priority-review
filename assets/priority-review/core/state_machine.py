"""Explicit case workflow transitions with append-only transition records."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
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
        event = {"case_id": self.case_id, "from_state": self.state,
                 "to_state": target, "actor": actor, "reason": reason,
                 "timestamp": datetime.now(timezone.utc).isoformat()}
        if self.repository is not None:
            event_id = f"{self.case_id}-{len(self.events) + 1:06d}"
            self.repository.put_immutable("workflow-events", event_id, event)
        self.events.append(event)
        self.state = target
        return event
