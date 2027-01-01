"""Case baseline creation using immutable local snapshots."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

from core.contracts import canonical_hash, utc_now
from core.version_manager import VersionManager
from storage.json_repository import JsonRepository





def build_baseline(case: Dict[str, Any]) -> Dict[str, Any]:
    """Build a deterministic immutable input baseline from a normalized case."""
    if not case.get("case_id") or not isinstance(case.get("case_version"), int):
        raise ValueError("case identity/version is required")
    snapshot = {"case_id": case["case_id"], "case_version": case["case_version"],
                "request_date": case.get("request_date"), "case_type": case.get("case_type"),
                "ipc_version": case.get("ipc_version", "IPC 2027.01"),
                "applicants": case.get("applicants", []), "documents": case.get("documents", []),
                "facts": case.get("facts", []), "ipc_codes": case.get("ipc_codes", []),
                "claimed_grounds": case.get("claimed_grounds", []),
                "evidence": case.get("evidence", []),
                "required_evidence_by_ground": case.get("required_evidence_by_ground", {}),
                "patent_text": case.get("patent_text", "")}
    baseline_id = canonical_hash(snapshot).split(":", 1)[1]
    return {"baseline_id": baseline_id, "case_id": case["case_id"],
            "case_version": case["case_version"], "snapshot": snapshot,
            "snapshot_hash": canonical_hash(snapshot), "created_at": utc_now()}


class CaseManager:
    def __init__(self, repository: JsonRepository):
        self.repository = repository
        self.versions: Dict[str, VersionManager] = {}

    def create_case(self, case_id: str, case_type: str, request_date: str) -> Dict[str, Any]:
        if case_type not in ("invention", "utility_model", "design", "reexamination", "invalidation"):
            raise ValueError("unsupported case_type")
        try:
            date.fromisoformat(request_date)
        except (TypeError, ValueError) as exc:
            raise ValueError("request_date must be a valid ISO date") from exc
        versions = self.versions.setdefault(case_id, VersionManager())
        if versions.case_version:
            raise ValueError("case already exists; use revise_case()")
        version = versions.new_case_version()
        case = {"schema_version": "2.0", "case_id": case_id,
                "case_version": version, "case_type": case_type,
                "request_date": request_date, "ipc_version": "IPC 2027.01", "applicants": [],
                "documents": [], "facts": [], "ipc_codes": [],
                "claimed_grounds": [], "evidence": [],
                "required_evidence_by_ground": {}, "patent_text": "",
                "status": "CREATED", "created_at": utc_now()}
        self.repository.put_immutable("cases", f"{case_id}-v{version}", case)
        return case

    def revise_case(self, case: Dict[str, Any], changes: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new immutable case version; never mutate the previous snapshot."""
        case_id = case.get("case_id")
        if not case_id or case_id not in self.versions:
            raise ValueError("case must be created by this manager before revision")
        forbidden = {"case_id", "case_version", "created_at"} & set(changes)
        if forbidden:
            raise ValueError("cannot overwrite identity/version fields: " + ", ".join(sorted(forbidden)))
        versions = self.versions[case_id]
        if case.get("case_version") != versions.case_version:
            raise ValueError("stale case version; reload the latest version before revising")
        next_version = versions.case_version + 1
        revised = dict(case)
        revised.update(changes)
        revised["case_version"] = next_version
        revised["revised_at"] = utc_now()
        self.repository.put_immutable("cases", f"{case_id}-v{next_version}", revised)
        versions.new_case_version()
        return revised

    def freeze_baseline(self, case: Dict[str, Any]) -> Dict[str, Any]:
        if not case.get("case_id") or not isinstance(case.get("case_version"), int):
            raise ValueError("case identity/version is required")
        if case.get("case_id") not in self.versions:
            raise ValueError("case must be created by this manager before baseline freeze")
        if case.get("case_version") != self.versions[case["case_id"]].case_version:
            raise ValueError("cannot freeze a stale case version")
        baseline = build_baseline(case)
        self.repository.put_immutable("baselines", baseline["baseline_id"], baseline)
        return baseline
