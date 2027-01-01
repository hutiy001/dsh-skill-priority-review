"""Case baseline creation using immutable local snapshots."""
from __future__ import annotations

from typing import Any, Dict, List

from core.contracts import canonical_hash, utc_now
from core.version_manager import VersionManager
from storage.json_repository import JsonRepository


class CaseManager:
    def __init__(self, repository: JsonRepository):
        self.repository = repository
        self.versions: Dict[str, VersionManager] = {}

    def create_case(self, case_id: str, case_type: str, request_date: str) -> Dict[str, Any]:
        versions = self.versions.setdefault(case_id, VersionManager())
        if versions.case_version:
            raise ValueError("case already exists; create a new case version instead")
        version = versions.new_case_version()
        case = {"schema_version": "2.0", "case_id": case_id,
                "case_version": version, "case_type": case_type,
                "request_date": request_date, "applicants": [],
                "documents": [], "facts": [], "ipc_codes": [],
                "status": "CREATED", "created_at": utc_now()}
        self.repository.put_immutable("cases", f"{case_id}-v{version}", case)
        return case

    def freeze_baseline(self, case: Dict[str, Any]) -> Dict[str, Any]:
        if not case.get("case_id") or not isinstance(case.get("case_version"), int):
            raise ValueError("case identity/version is required")
        snapshot = {"case_id": case["case_id"], "case_version": case["case_version"],
                    "request_date": case.get("request_date"), "case_type": case.get("case_type"),
                    "applicants": case.get("applicants", []), "documents": case.get("documents", []),
                    "facts": case.get("facts", []), "ipc_codes": case.get("ipc_codes", [])}
        baseline_id = canonical_hash(snapshot).split(":", 1)[1]
        baseline = {"baseline_id": baseline_id, "case_id": case["case_id"],
                    "case_version": case["case_version"], "snapshot": snapshot,
                    "snapshot_hash": canonical_hash(snapshot), "created_at": utc_now()}
        self.repository.put_immutable("baselines", baseline_id, baseline)
        return baseline
