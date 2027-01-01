# V2.0 Architecture

## Architecture style
A modular monolith designed for local/offline execution and staged migration. DSH registration remains in `index.js`; no microservice runtime is required.

## Layers
- **L1 DSH adapter**: Cordis plugin registration and dynamic SKILL.md loading.
- **L2 workflow/case**: state machine, case versions, fact confirmation and immutable input baselines.
- **L3 engines**: legal rule interpreter, IPC/classification facade, evidence assessment, document ingestion, evaluation orchestration and report renderer.
- **L4 governance/data**: date-aware legal Rule Registry, source manifest, data hashes and IPC edition metadata.
- **L5 arbitration/quality**: conflict detection, AI advisory boundary and six release gates.
- **L6 storage/audit**: immutable JSON snapshots and deterministic evaluation IDs.

## Legal and data semantics
- The 2017/2026 CNIPA legal source texts and transition notice have been verified against official CNIPA pages.
- Rule sets remain `draft_legal_review_required` and inactive until qualified legal review approves their structured clause mappings.
- Source verification is distinct from rule approval.
- Classification source provenance is verified; local row reconciliation remains pending. The Strategic Emerging Industries IPC 2020.01 baseline is confirmed by CNIPA's 2026-07-08 reply; the local 388 aggregated rows still require reconciliation against 1,872 official mapping relations.
- Bundled classification systems retain historical IPC baselines. IPC 2027.01 concordance and Locarno 16th edition integration remain outstanding.

## Non-negotiable boundaries
1. AI output is advisory and cannot mutate deterministic legal results.
2. User narrative is not an evidence object.
3. Unverified facts are UNKNOWN, never PASS.
4. Article 8 “一般不予” is a presumptive risk, not automatically an absolute prohibition.
5. Scope exclusions are distinct from substantive eligibility failures.
6. Only legally reviewed active rule sets can produce final legal determinations; draft rule sets produce provisional analysis only.
7. Reports bind to evaluation ID, case version, rule-set ID, source URL, data hashes and input baseline.

## Implemented
- Contracts, schemas, state machine, independent version manager and immutable case revisions/baselines.
- Official-source-aware Rule Registry with separate preview and final selection.
- 2017 and 2026 structured article catalogues and conservative legal-rule interpreter.
- Evidence provenance checks, local document parser, IPC and classification facades.
- End-to-end evaluation service, arbitration, six quality gates and JSON/Markdown report renderer.
- V2 JSON CLI and strict legacy compatibility adapter.
- CI for bundle validation, source/data governance and Python regression tests.

## Outstanding release gates
- Qualified legal review and approval of structured rules.
- Row-by-row classification reconciliation, including known 201/202, 388/1,872 and 584/585 count differences.
- IPC 2027.01 and Locarno 16th edition concordance.
- 100+ expert-reviewed golden cases.
- DSH real-runtime installation and end-to-end acceptance.
