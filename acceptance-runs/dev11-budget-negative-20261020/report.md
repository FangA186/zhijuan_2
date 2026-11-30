# DEV-11 admission fence offline evidence — 2026-10-20

Scope: proxy admission/dispatch accounting only. Synthetic requests and temporary SQLite files; no provider call, container restart, production ledger access, publication, Git commit or push.

## Result

41 tests PASS in `targeted.log`: 11 real-SQLite/concurrency admission checks including actual proxy-proof consumption by adapter, 10 migrated negative-evidence boundary checks, 8 existing current GPT Responses contract checks, 3 existing current SSE EOF checks, and 9 migrated receipt checks. The EOF fake proxy now supplies the new dispatch hook; real production storage is tested separately by the new suite. `check_code_lines.py` passes with zero maintained files above 200 lines.

The broader requested legacy regression ran 42 tests and FAILED; retained in `regression.log`. Legacy DeepSeek suites cannot import exports removed by the pre-existing GPT Responses migration (`RUN_NAME`/`RESERVE_CNY` from proxy and `output_chunks` from stream), use disallowed old model IDs, and assert the old `/beta/chat/completions` route. Receipt fixtures were subsequently migrated to current GPT model and allowed split system-marker semantics; all nine pass. Other legacy failures were not bypassed by weakening current routing or binding. Three EOF failures in that first run were the new hook missing on their transport fixture; fixture repaired and all three subsequently pass in `targeted.log`. Thus broader legacy regression is NOT PASS.

## Mechanism and safety boundary

Authenticated valid parser Run-Ref claims are serialized with BEGIN IMMEDIATE inside the existing accounting SQLite file. A random fence, raw request SHA256, role, model, proxy coverage start and timestamp are persisted before preflight. Only CLAIMED can become REJECTED or DISPATCH_INTENT. Both sync and SSE transports persist dispatch intent before opening provider I/O. Failure to claim/transition blocks transport. Duplicate references become CONFLICT and cannot reopen dispatch. Historical bound references cannot receive a new claim. Rejection persistence failure leaves CLAIMED and cannot create a negative conclusion.

Evidence uses one read transaction. Only explicit REJECTED fences may yield NEVER_DISPATCHED. Any positive bound receipt or any unbound reservation in any status blocks it. No since/time filtering excludes ambiguous old rows. Missing fence yields NO_ADMISSION_PROOF. The former calls==reservation-count “append_only_integrity” claim was removed; it never proved rows were not deleted. No inferred zero usage is written.

This is a trusted-service and private persistent-storage boundary, not cryptographic resistance against an operator with write access to the SQLite file or malicious proxy code. All deployed dispatch paths must use these hooks. Adapter must bind proof version, role/model/task/fence/digest and require coverage_started_at <= actual run started_at <= rejection.created_at. Without a real run time, no fold. Proxy restart conservatively starts a new coverage window. Old unbound author reservations can block all new negative attestations, intentionally.

Peer review: adapter now requires real since, coverage/time ordering and refuses existing provider IDs or nonempty usage before negative folding. Actual proxy-generated payload folds a new-run FAILED and retains UNKNOWN for an old-run window in the integration test. Business FAILED with cost UNKNOWN can be a separate recovery only if original cost/provider/usage evidence remains intact; it is not NEVER_DISPATCHED.

## Historical task

6dead88a predates this mechanism. No authoritative new proof can be backfilled from receipt 404, null usage, parser HTTP 503, ledger counts, or a newly replayed rejection. It must remain unknown with respect to dispatch/cost; a separately justified native-business FAILED recovery must preserve cost uncertainty. No live reconciliation was attempted here.

## Deployment dependencies (not deployed)

Mount these source files read-only at their matching `/app/<filename>` paths, keeping the existing ledger and all existing mounts/env/network unchanged:

- live_budget_proxy.py, live_budget_proxy_http.py, live_budget_proxy_cli.py
- live_budget_admission.py (NEW persistent fence writer)
- live_budget_evidence.py (NEW explicit proof reader)
- live_budget_status.py, live_budget_ledger.py, live_budget_receipts.py
- live_budget_responses.py, live_budget_upstream.py
- live_budget_stream.py, live_budget_stream_receipts.py, live_budget_stream_decode.py
- deepseek_json_contract.py, semantic_selector_contract.py
- Existing `/app/contracts` directory in full; existing raw API helper/capture dependencies remain mounted.

The durable admission table lives in the same existing budget SQLite file; do not use a fresh path. Old negative-admissions.sqlite is diagnostic legacy data and is no longer trusted for NEVER_DISPATCHED. Missing new mounts/schema/locked storage fail closed. Verify strict schema import, role contracts and no in-flight RESERVED before any deployment. Real deployed-container import, HTTP endpoint and browser behavior remain unverified.

Bug search was run for DEV-11 and the relevant BUG-20261009-032 and strict-preflight BUG-20261001-025 records were reviewed. Root coordinates Bug ledger, decision, impact, Notion and project finish records.
