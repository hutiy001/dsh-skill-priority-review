# Migration Plan

1. **M0 inventory**: freeze current CLI, output fields, data hashes and DSH loading behavior.
2. **M1 tests first**: add regression tests for existing IPC behavior and known unsafe legal verdict shortcuts.
3. **M2 contracts/governance**: introduce schemas, Rule Registry, source manifest and common error semantics.
4. **M3 engine extraction**: migrate IPC, legal, grounds, evidence and verdict logic one module at a time.
5. **M4 compatibility facade**: keep `priority_review.py` as the stable CLI entry while routing to new modules.
6. **M5 dual-run**: compare legacy and new results on reviewed cases; explain and approve every difference.
7. **M6 release**: run clean install, offline, security, regression and DSH runtime tests; retain rollback path.

Do not delete the legacy engine until all supported commands have parity coverage and the golden set passes.
