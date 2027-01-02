# Migration Plan and Status

## Completed in this PR
1. **M0 inventory**: preserved DSH entrypoint, Cordis registration, legacy CLI, data file locations and report path.
2. **M1 tests first**: added regression coverage for known unsafe legacy verdict shortcuts and V2 modules.
3. **M2 contracts/governance**: introduced schemas, source-aware legal registry, classification manifest, versioning and provenance.
4. **M3 staged extraction**: added legal, IPC/classification, evidence, document, evaluation and report modules.
5. **M4 compatibility facade**: retained strict legacy CLI and introduced a new normalized JSON V2 CLI.
6. **M5 dual-run foundation**: both legacy and V2 paths coexist; the 100-case expert golden corpus is still required for meaningful parity acceptance.

## Remaining before V2.0 release
1. Qualified legal review of both rule sets and activation decision.
2. Row-by-row classification data reconciliation and IPC 2027.01 concordance.
3. At least 100 expert-reviewed, anonymized golden cases with cited expected outcomes.
4. DSH real-runtime install, offline operation, document parsing and report acceptance.
5. Final clean install and security review; only then consider merging to main.

Do not delete the legacy engine or activate the legal registry until the corresponding parity, legal review and release gates have passed.
