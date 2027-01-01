# V2.0 Architecture

## Status
Architecture baseline implemented incrementally on `feat/priority-review-v2-architecture`. This document describes the target and the code currently present; it does not claim all legacy behavior has been migrated.

## Architecture
- **L1 DSH adapter**: keeps `index.js`, package metadata and Cordis registration stable.
- **L2 case/workflow**: owns case state, case versions and immutable input baselines.
- **L3 engines**: legal rules, IPC/classification, grounds, evidence and advisory AI analysis. Each returns an independent result.
- **L4 governance/data**: shared rule registry, source manifest, classification datasets and IPC reference versions.
- **L5 arbitration/quality**: detects conflicting claims and blocks incomplete evaluations.
- **L6 reporting/audit**: renders only frozen verdict snapshots.

Security and test/version governance are cross-cutting. The implementation is a modular monolith, not microservices.

## Non-negotiable boundaries
1. AI output is advisory and cannot mutate deterministic rule results.
2. A narrative assertion is not a submitted or verified evidence object.
3. Missing facts are UNKNOWN, not PASS or NOT_APPLICABLE.
4. Article 8 wording “一般不予” is surfaced as a presumptive adverse condition requiring review, not silently upgraded to an absolute prohibition.
5. Rule selection requires exactly one verified active rule set for request date and case type.
6. Reports must bind to a frozen evaluation ID and immutable input/rule/data versions.

## Current implementation status
- Added domain contracts, canonical hashing, case workflow/version management, conservative rule registry, data manifest validation, immutable local JSON repository, arbitration and six-gate quality control.
- Added legal-rule evaluator, Article 5/6 ground catalogues, evidence-object assessment, document ingestion, IPC facade and classification facade.
- Added strict compatibility CLI adapter to guard known unsafe shortcuts while retaining the existing legacy matching/report engine. The adapter now collects invention substantive-examination stage separately and keeps unverified legal sources provisional.
- Existing `priority_review.py` remains the legacy implementation behind the new IPC facade during staged migration. The new legal evaluator is data-driven but cannot make determinations until verified rules are authored and published. Full replacement of the legacy CLI/report path remains outstanding.
- The 2017 and 2026 legal rule sets and all three classification datasets remain unverified in the registry until official-source review is completed.
- Expert-reviewed golden dataset is not yet present; the directory contains its acceptance specification only.
