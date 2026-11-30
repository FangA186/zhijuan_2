# DEV-09 streaming function contract

Status: code fix and synthetic offline regression passed; budget proxy reload and Astra's independent acceptance remain pending.

## Failure evidence

The parent identified job `109021e4-2e2d-4f39-8f46-2363306e03ba`, created at `2026-10-10T14:33:12Z` and failed at `14:33:20Z`. Hermes reported `provider_stream_incomplete`; the filtered proxy event classified `unexpected_function` with stream deltas including `tool_calls`. No terminal usage was observed. This does not establish that the request was free: its prior result and fee remain unknown, and it was not replayed.

## Change and verification

`serve_stream` now passes the function name from its prepared strict request into the SSE decoder. The decoder accepts only that function; workbench and structure-parser roles require a function call and cannot fall back to plain JSON content. The legacy `return_exam_json` function and legacy text fallback remain compatible. SSE decoding moved to `tools/live_budget_stream_decode.py` so each maintained file stays under 200 lines.

Four no-network synthetic SSE tests passed: each new role through the actual `serve_stream` caller, cross-role function rejection, plain-text rejection for both roles, and legacy compatibility. `py_compile` passed for the changed modules. No real HTTP request, database write, model call, service restart, or replay occurred.

Deployment wiring: `infra/workflow-acceptance/compose.yaml` mounts `live_budget_stream_decode.py` read-only beside `live_budget_stream.py`. This is the only static `infra` manifest found that mounts the stream module. The parent will recreate the budget proxy with the existing runtime configuration.

Bug `BUG-20261010-006` records this separate streaming root cause. Reload the budget proxy before runtime validation. DEV-09 remains `IN_PROGRESS`; this report does not certify real parsing or product acceptance.
