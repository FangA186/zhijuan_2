# DEV-11 safe HTTP/SSE diagnostics — 2026-10-20

70 targeted offline tests PASS in tests.log: 11 new HTTP/phase/provider-error tests plus the existing 59 proxy/SSE/privacy/admission/receipt checks. No tests skipped. Maintained source/test files remain below 200 lines; diff check passes. All network transport in tests is mocked; only temporary SQLite is used. No model request, service restart, environment/model change, original-run replay or production ledger update was performed.

## New evidence for future requests

`responses_transport_phase` logs fixed phases before_open, headers_received and stream_consumed (plus http_error/non_sse_response). They retain actual prepared byte count, numeric upstream HTTP status, frame/byte count, normalized content type and separately named safe x_request_id/cf_ray. Missing/unknown MIME becomes missing/other; raw headers are never recorded. HTTP200 followed by read or parsing failure now settles UNKNOWN with HTTP200 instead of NULL. Phase before_open does not establish upstream acceptance; headers_received establishes an HTTP response, not successful model generation.

Response trace headers are never promoted into provider_request_id. Only real Responses event IDs supply that field. Actual token usage still requires real provider usage; no failure invents zero usage or automatically retries.

SSE error events, nested terminal response.error and JSON error frames without a type retain only whitelisted provider code/type and the parameter allowlist: max_output_tokens, model, input, text.format, text.format.schema, reasoning.effort or null. Unknown strings become unrecognized; messages, exception text, raw payload and reasoning are never logged or forwarded. Budget metadata reuses provider_error_code/type; safe param/phase/trace are available in structured logs only.

Malformed payloads can expose only body_kind enum empty/json_like/html_like/plain_text/invalid_utf8. A strictly fixed `[ERROR]` prefix permits bounded parsing of the following JSON error envelope and sets observed_gateway_error=true. Arbitrary surrounding prose is not scanned for JSON. This marker is not trusted evidence of zero usage or model rejection.

Non-SSE content types fail closed. The proxy reads at most 8193 bytes to classify a bounded JSON error, never sends HTML or provider body to the client, returns a fixed error and retains UNKNOWN accounting. Oversized bodies are marked truncated and not parsed. Existing 8 MiB SSE frame accumulation/discard behavior remains; urllib may still allocate an individual overlong physical line before returning it.

## Deployment mounts (not deployed here)

Add read-only:

- tools/live_budget_http_diagnostics.py -> /app/live_budget_http_diagnostics.py

Refresh read-only:

- tools/live_budget_stream.py -> /app/live_budget_stream.py
- tools/live_budget_sse.py -> /app/live_budget_sse.py

Keep prior live_budget_public_response.py, responses.py, admission/evidence/ledger/status/receipts/upstream/stream_receipts/contracts and all prior mounts and runtime environment unchanged. Test fixtures updated for explicit HTTP response headers; they do not represent deployed HTTP evidence.

## Historical boundary

Nothing in this patch reconstructs reservation1025's lost HTTP headers, frames or usage. Original f35c77ff remains UNKNOWN and is not replayed. A separately authorized new schema-only diagnostic may reveal a repeatable category, but cannot supply historical billing or success evidence for1025.
