# V2.0 Interface Contracts

All cross-module payloads should carry `schema_version`, `case_id`, `case_version`, `evaluation_id` where applicable, and explicit source/version provenance.

## Domain objects
- Case: `schemas/case.schema.json`
- Evidence: `schemas/evidence.schema.json`
- Verdict snapshot: `schemas/verdict.schema.json`
- Python dataclasses and canonical hash: `core/contracts.py`

## Engine result
```json
{
  "engine": "legal|ipc|classification|evidence|ai",
  "status": "PASS|FAIL|UNKNOWN|HUMAN_REVIEW|CONFLICTED",
  "findings": [{"claim_id": "stable-id", "status": "PASS", "source_id": "SRC-id"}],
  "warnings": [],
  "provenance": {"engine_version": "2.0.0", "rule_set_id": "RULESET-id"}
}
```

## Safety semantics
- Missing input is UNKNOWN.
- User narrative is not evidence. Evidence requires an uploaded source document, stable hash, location and review state.
- AI conflicts are not averaged away; they become unresolved human-review items.
- A missing gate result is UNKNOWN and blocks a final-ready state.
- Immutable repository writes reject overwrites and validate IDs against path traversal.
