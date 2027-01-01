"""Stable, dependency-free domain contracts used by v2 modules."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from typing import Any, Dict, List, Optional


class CheckStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    CONFLICTED = "CONFLICTED"


class EvidenceStatus(str, Enum):
    SUFFICIENT = "SUFFICIENT"
    INSUFFICIENT = "INSUFFICIENT"
    UNKNOWN = "UNKNOWN"
    CONFLICTED = "CONFLICTED"


class GateStatus(str, Enum):
    PASS = "PASS"
    BLOCKED = "BLOCKED"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_hash(value: Any) -> str:
    """Hash canonical JSON so snapshots are stable across key ordering."""
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SourceLocation:
    page: Optional[int] = None
    paragraph: Optional[int] = None
    table: Optional[int] = None
    row: Optional[int] = None
    column: Optional[int] = None
    locator: Optional[str] = None


@dataclass
class Fact:
    fact_id: str
    fact_key: str
    value: Any
    verification_status: str = "unverified"
    source_document_id: Optional[str] = None
    source_location: SourceLocation = field(default_factory=SourceLocation)
    extraction_method: str = "manual"
    verified_by: Optional[str] = None
    verified_at: Optional[str] = None


@dataclass
class Evidence:
    evidence_id: str
    evidence_type: str
    source_document_id: str
    source_hash: str
    claim: str
    source_location: SourceLocation = field(default_factory=SourceLocation)
    extraction_status: str = "extracted"
    authenticity_status: str = "unknown"
    relevance_status: str = "unassessed"
    review_status: str = "pending"
    supports_ground_ids: List[str] = field(default_factory=list)


@dataclass
class EvaluationContext:
    case_id: str
    case_version: int
    input_baseline_id: str
    request_date: str
    case_type: str
    rule_set_id: str
    data_snapshot_id: str
    engine_version: str = "2.0.0"
    created_at: str = field(default_factory=utc_now)


@dataclass
class EngineResult:
    engine: str
    status: str
    findings: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    provenance: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VerdictSnapshot:
    evaluation_id: str
    context: EvaluationContext
    legal_applicability: Dict[str, Any]
    evidence_sufficiency: Dict[str, Any]
    conflicts: List[Dict[str, Any]]
    quality_gate: Dict[str, Any]
    recommendations: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
