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



def map_ipc_codes(codes: Iterable[str], source_version: str, target_version: str,
                  crosswalk_path: str) -> Dict[str, Any]:
    """Map codes only through an imported, reviewed, source-located concordance."""
    import json
    from pathlib import Path

    crosswalk = json.loads(Path(crosswalk_path).read_text(encoding="utf-8"))
    if crosswalk.get("status") != "reviewed":
        return {"status": "UNAVAILABLE", "mapped_codes": [],
                "unmapped_codes": list(codes),
                "reason": "IPC crosswalk has not completed import and independent review"}
    if crosswalk.get("target_version") != target_version:
        return {"status": "VERSION_MISMATCH", "mapped_codes": [],
                "unmapped_codes": list(codes), "reason": "crosswalk target edition mismatch"}
    index = {}
    for row in crosswalk.get("mappings", []):
        if row.get("review_status") != "reviewed" or not row.get("source_locator"):
            continue
        if row.get("source_version") != source_version:
            continue
        key = normalize_ipc(row.get("source_code", ""))
        if key in index:
            raise ValueError(f"duplicate reviewed crosswalk source code: {key}")
        targets = [normalize_ipc(x) for x in row.get("target_codes", [])]
        if any(not validate_ipc(x) for x in targets):
            raise ValueError(f"invalid target IPC code in crosswalk: {key}")
        index[key] = targets

    mapped, unmapped = [], []
    for raw in codes:
        code = normalize_ipc(raw)
        if not validate_ipc(code):
            unmapped.append(raw)
        elif source_version == target_version:
            mapped.append(code)
        elif code not in index:
            unmapped.append(code)
        else:
            mapped.extend(index[code])
    mapped = list(dict.fromkeys(mapped))
    return {"status": "MAPPED" if not unmapped else "PARTIAL",
            "mapped_codes": mapped, "unmapped_codes": unmapped,
            "source_version": source_version, "target_version": target_version}
