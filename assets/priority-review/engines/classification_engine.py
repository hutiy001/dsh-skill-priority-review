"""Classification matching with official-source and row-reconciliation gates."""
from __future__ import annotations

from typing import Any, Dict, Iterable

from engines.ipc_engine import match_classification
from governance.data_registry import DataRegistry


def evaluate(ipc_codes: Iterable[str], patent_text: str, manifest_path: str) -> Dict[str, Any]:
    provenance = DataRegistry(manifest_path).validate()
    hits = match_classification(ipc_codes, patent_text)
    reconciliation_complete = provenance.get("reconciliation_complete") is True
    status = "MATCHED_REVIEWED" if reconciliation_complete else "PROVISIONAL_MATCHES"
    limitations = [
        "Classification tables are statistical reference relationships, not statutory eligibility criteria.",
        "Official source provenance is verified, but local extracted rows have not completed full row-by-row reconciliation.",
        "Bundled classification systems retain historical IPC baselines; current IPC 2026.01 concordance has not been completed.",
    ]
    if reconciliation_complete:
        limitations = [
            "Classification tables are statistical reference relationships, not statutory eligibility criteria.",
            "The dataset's rows were reviewed against the official attachment; the historical IPC baseline still must be interpreted as published.",
        ]
    return {"status": status, "hits": hits, "data_provenance": provenance,
            "limitations": limitations}
