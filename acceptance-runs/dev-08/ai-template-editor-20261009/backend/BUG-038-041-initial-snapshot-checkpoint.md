# DEV-08 backend follow-up: sanitizer, section score and initial parser snapshot

Date: 2026-10-09. No model call was made in this follow-up.

## Changes

- BUG-038: `hydrate_mapping` now checks the original compact map, sanitizes labels, then rebuilds the node index from the sanitized mapping. Hydration uses the same sanitized section titles, question labels and option labels as the document title. A synthetic answer-only marker across all four public label locations is absent from the public document while its exact source remains in the private answer response.
- BUG-041: missing `section.score_x100` now produces a section-scoped `field` unresolved issue. `validate_confirmation` rejects a null/nonpositive section score even when a caller removes the issue; an explicitly entered section score is accepted when it matches known leaf-score totals. No missing score is inferred or distributed.
- Initial AI parse result: normal successful parse commits now retain an internal `initial_parse_result` in the private template-parse job snapshot in the same transaction as draft and private-answer writes. Late completed proposals also preserve the initial result before adoption. The snapshot includes document, private answer/unclassified data, source revision and draft/output version. Public job responses continue using the explicit safe metadata allowlist.

## Historical acceptance jobs

A read-only query against `zhijuan_dev08_acceptance_20260930` verified that main-pro job `04aa795d-7f68-43e0-be2a-00cec1694d2d` was COMPLETED with current draft/output version 3, and long-pro job `27b846e0-62be-4411-a0b1-13c63aba6507` was COMPLETED with current draft/output version 2. Both source revisions matched and neither had an existing initial snapshot. Before the pending editor actions, a single guarded transaction copied the exact current versioned document and private answer record into each job's private `initial_parse_result`; it did not edit drafts, answer rows, source bundles, or model/native outputs. A read-back verified both copies equal their original draft/private rows and source revision; metadata-only receipt is `initial-parse-backfill-readback.json`.

The running API at port 50216 returned HTTP 502 during a read-only public-job check, so this follow-up does not claim live API read-back. Public projection is instead covered by unit tests. The stored field is not part of `_public_parse_job`.

## Verification

- Local deterministic document/parser/source/private tests: 43/43 PASS.
- Dedicated PostgreSQL/API/FakeParser tests: 3/3 PASS. They check normal parse initial document/private result survives teacher edits, late parse proposal retains the original snapshot after explicit adoption, public job responses omit `initial_parse_result`, and section score null is rejected by the actual confirm API until a matching explicit score is saved.
- `.venv/bin/python tools/check_code_lines.py`: zero maintained files over 200 lines.
- `git diff --check`, `bug_memory.py check` (111 records), and YAML parse of both Bug records and the DEV-08 handoff: PASS.

The backfilled historical snapshot writes were restricted to the two named completed parse jobs in the DEV-08 acceptance database, after asserting the original `.env` host/database and the selected connection's `current_database()`.
