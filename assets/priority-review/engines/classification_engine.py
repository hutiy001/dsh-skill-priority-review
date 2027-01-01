"""Version-aware classification matching with strict historical IPC boundaries."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable

from engines.ipc_engine import match_classification
from governance.data_registry import DataRegistry


def _version(value: str) -> str:
    return str(value or "").upper().replace("IPC", "").strip()


def evaluate(ipc_codes: Iterable[str], patent_text: str, manifest_path: str,
             ipc_version: str = "IPC 2027.01") -> Dict[str, Any]:
    provenance = DataRegistry(manifest_path).validate()
    raw_hits = match_classification(ipc_codes, patent_text)
    table_versions = {
        Path(item["path"]).stem: item.get("ipc_base", "")
        for item in provenance["datasets"]
    }
    baseline_verification = {
        Path(item["path"]).stem: item.get("ipc_base_verification", "unverified")
        for item in provenance["datasets"]
    }
    input_version = _version(ipc_version)
    compatible_hits = []
    unmapped_candidates = []
    for hit in raw_hits:
        source_version = table_versions.get(hit.get("table"), "")
        baseline_ok = baseline_verification.get(hit.get("table")) not in (
            "conflicted_pending_primary_source_review", "unverified", None
        )
        if source_version and _version(source_version) == input_version and baseline_ok:
            compatible_hits.append(hit)
        else:
            unmapped_candidates.append({
                **hit,
                "candidate_only": True,
                "table_ipc_version": source_version,
                "table_ipc_baseline_verification": baseline_verification.get(hit.get("table")),
                "input_ipc_version": ipc_version,
                "warning": "IPC edition mismatch; no verified concordance was applied."
            })
    reconciliation_complete = provenance.get("reconciliation_complete") is True
    compatible_tables = [name for name, version in table_versions.items()
                         if _version(version) == input_version and
                         baseline_verification.get(name) not in ("conflicted_pending_primary_source_review", "unverified", None)]
    fully_reviewed = reconciliation_complete and bool(compatible_tables)
    status = "MATCHED_REVIEWED" if fully_reviewed else "PROVISIONAL_MATCHES"
    limitations = [
        "Classification tables are statistical reference relationships, not statutory eligibility criteria.",
        "CNIPA clarifies that the same IPC code may map to multiple industry categories; IPC alone cannot determine industry or legal eligibility. Apply table keywords and substantive technical review.",
        "Official source provenance is verified, but local extracted rows have not completed full row-by-row reconciliation.",
        "Bundled classification systems retain historical IPC baselines; current IPC 2027.01 concordance has not been completed.",
        "The Strategic Emerging Industries table uses IPC 2020.01, explicitly confirmed by CNIPA's 2026-07-08 official reply. Its local rows remain provisional until the 388 aggregated rows are reconciled against the 1,872 official mapping relations.",
        "Hits from a table with a different IPC edition are shown only as unmapped candidates and are excluded from compatible_hits.",
    ]
    if fully_reviewed:
        limitations = [
            "Classification tables are statistical reference relationships, not statutory eligibility criteria.",
            "CNIPA clarifies that IPC alone cannot determine industry status; table keywords and substantive technical review remain necessary.",
        ]
    return {
        "status": status,
        "input_ipc_version": ipc_version,
        "table_ipc_versions": table_versions,
        "compatible_hits": compatible_hits,
        "hits": compatible_hits,
        "unmapped_candidate_hits": unmapped_candidates,
        "version_mismatches": [name for name, version in table_versions.items()
                               if _version(version) != input_version or
                               baseline_verification.get(name) in ("conflicted_pending_primary_source_review", "unverified", None)],
        "baseline_conflicts": [name for name, status in baseline_verification.items()
                              if status == "conflicted_pending_primary_source_review"],
        "data_provenance": provenance,
        "limitations": limitations,
    }
