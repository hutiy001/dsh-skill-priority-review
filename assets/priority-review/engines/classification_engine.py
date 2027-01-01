"""Classification-table matching with explicit dataset provenance."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable

from engines.ipc_engine import match_classification
from governance.data_registry import DataRegistry


def evaluate(ipc_codes: Iterable[str], patent_text: str, manifest_path: str) -> Dict[str, Any]:
    provenance = DataRegistry(manifest_path).validate()
    hits = match_classification(ipc_codes, patent_text)
    return {
        "status": "HUMAN_REVIEW" if provenance.get("source_verification") != "verified" else "MATCHED",
        "hits": hits,
        "data_provenance": provenance,
        "limitations": [
            "Classification-table hits are statistical reference relationships, not statutory eligibility.",
            "Dataset provenance is unverified until official source review is completed."
        ] if provenance.get("source_verification") != "verified" else [
            "Classification-table hits do not by themselves establish statutory eligibility."
        ]
    }
