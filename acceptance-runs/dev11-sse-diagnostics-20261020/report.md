# DEV-11 Responses SSE protocol diagnostics — 2026-10-20

## Scope and result

Root reported real gpt-6.1-sol semantic job f35c77ff / run_ddb0628c2f764f15bd001db6faa7efd6 failed after approximately 41 seconds with no terminal. Reservation 1025 remained UNKNOWN without usage/provider ID; proxy logged only error_type=ValueError. This subtask did not read or modify that live row, call any model, restart any service, change model/environment configuration or replay any run.

The code path confirms malformed JSON/shape previously aborted stream iteration immediately. That can discard a later terminal usage event; it does not establish what bytes the historical provider actually sent. The historical cause and fees remain UNKNOWN.

59 offline tests PASS in tests.log, including 14 new malformed-stream/diagnostic cases, 4 new public-projection cases and 41 current proxy/admission/receipt/Responses/EOF checks. No tests skipped. Code-line gate PASS; changed maintained source/test files remain below 200 physical lines. All transport calls are fixture-mocked and temporary SQLite is used for accounting checks.

## Behavior

- Bad JSON, invalid UTF8/surrogates, scalar/array JSON, missing event type, malformed terminal, duplicate terminal, provider error, unsupported event type, and oversized frame map to fixed whitelisted reason codes.
- The first corrupt frame produces one fixed public protocol error. Later frames continue being consumed for real provider terminal/usage. No partial content or completed event is sent after corruption. A later real terminal records INVALID_OUTPUT and actual usage; EOF without terminal remains UNKNOWN and usage is not invented. No retry exists.
- Network failure after valid terminal conservatively remains UNKNOWN while retaining already observed provider ID/model/usage. A valid created/in_progress snapshot may supply a safe provider ID even if terminal never arrives.
- Safe logs contain fixed event name, integer reservation/frame/byte/error counts, exception class and only enumerated event/reason labels. Unknown upstream labels become unrecognized. No input/output frame body, exception message, prompt, reasoning or credential is logged.
- Provider error messages are never forwarded. All response snapshots, including created and in_progress, use explicit public field projection; reasoning items, prompt/instructions, metadata and unknown extra fields are excluded. Known delta/item/part events retain only their public fields. The same public_response helper also protects the existing synchronous path.
- Frames accumulating above 8 MiB are discarded until the next blank delimiter, with one error count and complete byte accounting; a later valid terminal is still consumed. urllib can still allocate one overlong physical line before returning it. This change intentionally does not replace urllib's line-reading strategy.

## Deployment (root only; not performed here)

Additional/new read-only mounts:

- tools/live_budget_sse.py -> /app/live_budget_sse.py
- tools/live_budget_public_response.py -> /app/live_budget_public_response.py

Updated files must also be mounted/refreshed:

- tools/live_budget_stream.py -> /app/live_budget_stream.py
- tools/live_budget_responses.py -> /app/live_budget_responses.py

Retain all prior proxy/admission/status/receipt/stream_receipts/upstream/contracts/ledger mounts, runtime model environment and secrets unchanged. Full prior dependency list remains in ../dev11-budget-negative-20261020/report.md. No real provider request should be used as a diagnostic retry of f35c77ff; UNKNOWN requires its own reconciliation evidence.

## Review and remaining evidence

Sibling reconciliation reviewed malformed/error/unknown and created-snapshot privacy cases; requested fixes are implemented and covered with private sentinel assertions. Root retains responsibility for Bug/Notion/decision/impact records and any deployment. Deployed-container import, real future stream behavior, runtime role checks and browser acceptance are not verified by this offline report.
