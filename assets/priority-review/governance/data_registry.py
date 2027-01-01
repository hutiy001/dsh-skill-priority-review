"""Read-only dataset manifest validation and immutable snapshot identifiers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict


class DataRegistryError(ValueError):
    pass


class DataRegistry:
    def __init__(self, manifest_path: str):
        self.path = Path(manifest_path)
        self.root = self.path.parent
        self.manifest = json.loads(self.path.read_text(encoding="utf-8"))

    def validate(self) -> Dict[str, Any]:
        datasets = self.manifest.get("datasets")
        if not isinstance(datasets, list) or not datasets:
            raise DataRegistryError("manifest must contain a non-empty datasets list")
        checked = []
        for item in datasets:
            rel = Path(item["path"])
            path = (self.root / rel).resolve()
            if self.root.resolve() not in path.parents:
                raise DataRegistryError(f"dataset path escapes manifest root: {rel}")
            if not path.is_file():
                raise DataRegistryError(f"dataset file missing: {rel}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            expected = item.get("sha256")
            if expected and expected != digest:
                raise DataRegistryError(f"dataset hash mismatch: {rel}")
            payload = json.loads(path.read_text(encoding="utf-8"))
            count = len(payload.get("entries", []))
            if item.get("entry_count") is not None and count != item["entry_count"]:
                raise DataRegistryError(f"entry count mismatch: {rel}: {count}")
            checked.append({"dataset_id": item["dataset_id"], "path": str(rel),
                            "sha256": digest, "entry_count": count,
                            "official_statistics": item.get("official_statistics", {}),
                            "source_url": item.get("source_url"),
                            "ipc_base": item.get("ipc_base"),
                            "ipc_base_verification": item.get("ipc_base_verification", "unverified"),
                            "review_status": item.get("review_status", "unverified"),
                            "reconciliation_note": item.get("reconciliation_note")})
        reconciliation_complete = all(x["review_status"] == "reviewed" for x in checked)
        return {"datasets": checked,
                "source_verification": self.manifest.get("source_verification", "unverified"),
                "dataset_reconciliation": self.manifest.get("dataset_reconciliation", "pending"),
                "reconciliation_complete": reconciliation_complete,
                "ipc_currency": self.manifest.get("ipc_currency", {}),
                "design_classification": self.manifest.get("design_classification", {}),
                "classification_interpretation": self.manifest.get("classification_interpretation", {})}
