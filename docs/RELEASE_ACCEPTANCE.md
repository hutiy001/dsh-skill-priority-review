# V2.0 Release Acceptance Pack

This checklist separates engineering CI from independent legal, data and DSH acceptance. A green GitHub Actions run is necessary but never sufficient for release.

## Gate R1 — legal professional sign-off

For each rule set (CN-PRIORITY-2017-76 and CN-PRIORITY-2026-85), a qualified Chinese patent-law professional must:
- verify every rule ID against the official text and transition notice;
- verify case type, applicant/requester role, grounds, exceptions, consent scope, required documents, recommendation exceptions and procedural deadlines;
- run every relevant golden case and approve the expected result;
- record reviewer name, professional qualification/organization, review date, rule-set hash, reviewed rule IDs, findings, remediation and signed approval artifact;
- explicitly authorize activation. Engineering must not change registry status to active without this approval.

Template: `release/legal-review-signoff.template.json`.

## Gate R2 — classification source reconciliation

For each official CNIPA attachment:
- preserve the downloaded original and SHA-256;
- convert the official rows into the canonical comparison format;
- reconcile every row by stable code/name, IPC expression, inclusion/exclusion expression, keywords and page/paragraph locator;
- explain all official aggregate statistics vs local extraction counts;
- record every intentional merge, split, omitted heading and duplicate;
- have a second reviewer independently verify the reconciliation.

Canonical row schema: `assets/priority-review/schemas/classification-row.schema.json`.
Comparison command (after preparing canonical official JSON): `python scripts/reconcile-classification.py --table green --official path/to/official.json`.

## Gate R3 — IPC and Locarno edition mapping

- Import official IPC 2026.01 ↔ 2027.01 concordance data in both directions.
- Validate mapping cardinality and one-to-many / many-to-one / deleted / new symbols.
- Build historical chains only where each adjacent edition is verified.
- Add Locarno 16th edition and product-term transfer mapping for design cases.
- Never infer missing mappings. Unmapped/deleted/ambiguous symbols remain unresolved and visible.

## Gate R4 — expert golden corpus

At least 100 anonymized cases, each independently reviewed by a qualified patent-law professional. Required fields are defined by `tests/golden_cases/case.schema.json`. Synthetic tests, generated examples and CI mutation variants do not count toward this corpus.

## Gate R5 — DSH real-runtime acceptance

Run on the user's actual DSH environment and record:
1. DSH version, OS, Python version and plugin manager version.
2. Clean bundle installation and skill discovery.
3. Resource path resolution after install (not from the source checkout).
4. Legacy command smoke tests: `tables`, `lookup`, `match`, `judge`.
5. V2 CLI freeze/evaluate/report workflow with anonymized TXT, DOCX and text-based PDF.
6. Offline run with network disabled; confirm no patent data leaves the machine.
7. Chinese paths, spaces, Unicode filenames, large files and malformed/corrupt document handling.
8. Evidence provenance, immutable baseline tamper detection, report reproducibility and case revision.
9. Upgrade/reinstall and rollback test.
10. Attach logs with personal/patent data redacted and mark each result PASS/FAIL/BLOCKED.

Template: `release/dsh-acceptance.template.json`.

## Gate R6 — security and deployment

- Confirm encrypted storage and OS-level access controls for unpublished patent materials.
- Review backup, retention and deletion of source files, extracted text, caches and reports.
- Review dependency lock/pinning, vulnerability scanning and clean offline installation.
- Verify logs do not disclose applicant identity, unpublished claims or full patent text.

## Release decision

A release is allowed only when R1–R6 are all `PASS`. A maintainer must record the exact release commit SHA and approve the merge. Until then keep the PR open and unmerged; the default legal rules stay draft/inactive.
