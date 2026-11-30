# DEV-11 compatible private SSE extension handling — 2026-10-20

76 targeted offline tests PASS in tests.log: six new extension/compatibility tests plus the previous 70 HTTP/SSE/privacy/admission/receipt tests. Source/test files remain below 200 physical lines, code-line gate and diff check pass. All transport calls are mocked in regression tests. Runtime SDK source was inspected through a read-only container command; no model call, service restart, environment change, original-run replay or ledger update was performed.

## Root cause corrected

Root's separately authorized schema-only probe 1027 reportedly received HTTP200, a real response.completed and real usage, but an unknown event triggered the previous unsupported_event_type failure. The proxy incorrectly equated “not allowed to expose this event” with “the entire stream is invalid.” This subtask does not infer the exact event received by1027 from incomplete logs.

The deployed parser's locked openai SDK is2.24.0. Its ResponseStreamEvent union includes response.reasoning_text.delta/done, response.queued and response.output_text.annotation.added, all omitted by the small local forwarding list. These source files were directly verified; no internet source or guessed event names were used.

## Correct behavior

All response.reasoning prefixes, including future variants, are discarded before public projection or accounting extraction. Other unknown non-error events are discarded in full. They cannot supply output, provider ID, token usage, terminal state or provider error metadata. Only fixed ignored_events count and ignored_event_family enum reasoning/response_extension/other are logged; raw unknown type/content is not logged or forwarded.

A real later completed event can succeed and retain its actual usage/provider ID. Successful accounting does not bypass Hermes's existing strict business schema and semantic validation. Ignored events without a terminal still yield UNKNOWN; usage remains unknown.

Explicit error families, malformed JSON/UTF8, malformed or duplicate terminal, and non-SSE responses retain the prior failure behavior. The original error→completed failure assertion remains; the former unknown→completed failure assertion is replaced by privacy-preserving ignore→completed success tests. New minimal fixtures use actual SDK2.24.0 reasoning_text event field shapes, with synthetic content and real-shaped terminal usage; they are not captured provider output.

## Deployment (not performed here)

Refresh existing read-only mounts:

- tools/live_budget_sse.py -> /app/live_budget_sse.py
- tools/live_budget_http_diagnostics.py -> /app/live_budget_http_diagnostics.py

No additional runtime dependency or mount is introduced. Keep all previous proxy/public-response/schema/ledger mounts and model/environment configuration. Container reload/deployment and any separately authorized new probe remain root responsibilities.

Historical1025 remains UNKNOWN; no facts from1027 or these fixtures establish its token usage or upstream acceptance. Historical1027 accounting is likewise not changed here.
