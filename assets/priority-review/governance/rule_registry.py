"""Date-aware rule registry. Only verified, active rules can be selected."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
from typing import Any, Dict, List


class RuleRegistryError(ValueError):
    pass


class RuleRegistry:
    def __init__(self, path: str):
        self.path = Path(path)
        with self.path.open("r", encoding="utf-8") as stream:
            self.data = json.load(stream)
        if self.data.get("schema_version") != "1.0":
            raise RuleRegistryError("Unsupported rule registry schema_version")
        self.rule_sets = self.data.get("rule_sets", [])
        if not isinstance(self.rule_sets, list):
            raise RuleRegistryError("rule_sets must be a list")

    def select(self, request_date: str, case_type: str) -> Dict[str, Any]:
        try:
            target = date.fromisoformat(request_date)
        except (TypeError, ValueError) as exc:
            raise RuleRegistryError("request_date must be a valid ISO date (YYYY-MM-DD)") from exc
        candidates: List[Dict[str, Any]] = []
        for item in self.rule_sets:
            if item.get("status") != "active" or item.get("source_verification") != "verified":
                continue
            start = date.fromisoformat(item["effective_from"])
            end = date.fromisoformat(item["effective_to"]) if item.get("effective_to") else None
            if target < start or (end and target > end):
                continue
            types = item.get("case_types", [])
            if types and case_type not in types:
                continue
            candidates.append(item)
        if len(candidates) != 1:
            reason = "no verified active rule set" if not candidates else "ambiguous active rule sets"
            raise RuleRegistryError(f"{reason} for {request_date} / {case_type}")
        return candidates[0]
