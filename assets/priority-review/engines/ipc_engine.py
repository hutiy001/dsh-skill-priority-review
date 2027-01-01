"""Stable IPC engine facade over the legacy parser during staged extraction."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from typing import Any, Dict, Iterable, List


_LEGACY_PATH = Path(__file__).resolve().parents[1] / "tools" / "priority_review.py"
_SPEC = importlib.util.spec_from_file_location("priority_review_ipc_legacy", _LEGACY_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("legacy IPC engine could not be loaded")
_LEGACY = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _LEGACY
_SPEC.loader.exec_module(_LEGACY)


def normalize_ipc(code: str) -> str:
    return _LEGACY.norm_code(code)


def validate_ipc(code: str) -> bool:
    return _LEGACY.is_valid_ipc(normalize_ipc(code))


def parse_expression(raw: str) -> List[Any]:
    """Return parsed include/exclude groups; retain the source parser semantics."""
    return _LEGACY._parse_ipc_expr(raw)


def match_code(token: str, code: str) -> bool:
    if not validate_ipc(code):
        return False
    return bool(_LEGACY.code_matches_tok(token, normalize_ipc(code)))


def match_classification(ipc_codes: Iterable[str], patent_text: str = "") -> List[Dict[str, Any]]:
    normalized = []
    for code in ipc_codes:
        value = normalize_ipc(code)
        if not validate_ipc(value):
            raise ValueError(f"invalid IPC code: {code}")
        if value not in normalized:
            normalized.append(value)
    entries = _LEGACY.build_entries()
    return _LEGACY.run_match(entries, normalized, patent_text)
