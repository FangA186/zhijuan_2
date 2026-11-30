# Office profile and restricted transport verification

Date: 2026-11-13

## Scope

Two restricted DSH profiles were launched through `DshAgentAdapter._launch`. Each performed only the SDK `initialize` handshake. No `session/prompt` was sent; no model turn or billing call occurred. Settings were used internally; credentials and configured endpoint values were not printed.

## Results

- `material_understanding`: PASS, 0.639 s, server identity `deepseek-harness-sdk-runtime` version `0.0.1`.
- `error_explainer`: PASS, 0.460 s, same server identity.
- Profile patch uses an isolated temporary DSH_HOME for each launch.
- Material role enables `tool-skill` and `tool-bash`, keeps the base bash sandbox, enables the packaged `workspace-dependencies` and `skill-office` rows, and sets `sandbox-policy` to `workspace-write` rooted at the task scratch workspace. The Office package paths resolve to this installation's bundled runtime, seven Office skills, Node executable, and unpacked LibreOffice Kit CLI.
- Error-explainer role continues to disable all shipped `tool-*` providers and `mcp-resources`.
- The restricted process policy supplies OS-level read/write/network rules. The role configuration keeps staged source files outside the writable scratch root; the parent process's isolation layer denies writes to staged materials and reads from the real user home/other task temp roots.

## Provider proxy tests

Two offline tests passed. The proxy rejects unauthenticated requests and paths outside the two approved chat-completions routes. A redirect response is returned without following it to the redirect target. Test upstreams listen only on loopback; no provider or internet request was made.

## Limits

These checks prove profile initialization and package wiring, not that a model successfully reads a supplied DOCX. No Office CLI conversion or model prompt was run. DSH's own bash sandbox constrains file effects but does not block networking; the restricted macOS process policy supplies the network denial except for the per-run loopback provider proxy. The separate material-understanding `_launch` handshake used the configured proxy transport but did not submit a request through it.
