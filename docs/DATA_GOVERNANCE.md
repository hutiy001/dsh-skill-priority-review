# Data and Rule Governance

## Legal rule registry
`assets/priority-review/data/legal/registry.json` is the only selector for versioned legal rules. The CNIPA 2017 No.76 and 2026 No.85 official source texts and the 2026-08-26 transition notice are verified and linked. Request submission date selects the correct historical regime.

Each rule set remains `status=draft` and `rule_authoring_status=draft_legal_review_required`. Preview selection is allowed only for source-verified rule sets and always returns `PROVISIONAL_*`; final selection requires `status=active` and `rule_authoring_status=reviewed`. Only qualified legal review may authorize that state transition.

## Classification datasets
`source-manifest.json` distinguishes source provenance from row reconciliation. The three CNIPA official source publications are verified, but local data reconciliation is pending:
- Green: 201 local JSON rows; official source reports 202 IPC subclasses.
- Strategic emerging industries: 388 local aggregated rows; official publication describes 1,872 mapping relations.
- Key digital technologies: 584 local rows; official statistics report 585 technology branches.

These are not equivalent counting units; row-level comparison is required before any dataset is marked reviewed.

## Classification versioning
The local data preserve original IPC baselines: Green IPC 2023; Digital IPC 2022; Strategic local metadata IPC 2020.01. CNIPA's 2026-07-08 official reply explicitly confirms the 2021 Strategic table uses IPC 2020.01 and that its keywords narrow the IPC scope. The earlier 2026-04-29 inquiry question mentioned 2006.01, but that reply did not confirm the premise. The baseline is now marked verified as IPC 2020.01; row-by-row reconciliation remains pending. CNIPA uses IPC 2027.01 from 2027-01-01. Do not silently relabel historical tables or directly match new codes without the official revision concordance. Locarno 16th edition is also effective from 2027-01-01 and is not yet integrated.

## Change impact
Any legal rule or classification-data change must update provenance, source date, effective date, manifest/hash, run validation and regression tests, and document affected rules/entries. Historical evaluations retain their original rule-set and data identifiers.


## Classification interpretation
CNIPA's 2026-06-24 patent-documentation response explicitly states that the same IPC code may relate to multiple industry categories; IPC alone is not a sufficient basis for deciding whether a patent belongs to a strategic emerging industry. Use the table's keyword qualifiers and substantive technical review. The Key Digital Technologies 2023 source likewise says IPC-to-branch mappings are statistical relationships and keyword summaries further limit the mapping.
