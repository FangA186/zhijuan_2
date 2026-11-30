# DSH role tool-policy handshake verification

Date: 2026-11-13

## Scope

No user profile/config or credential files were read. DSH ran only with fresh temporary `DSH_HOME` directories. No `session/prompt` was sent; no model turn or billing call occurred.

## Error-explainer role

- Temporary DSH_HOME: `/private/var/folders/tz/t_bv89vn2fj208mxl1h5c2xh0000gn/T/dsh-error-policy-3m1_bm9k`
- Patch: `$DSH_HOME/cordis.patch.yml`
- Command: `dsh --profile sdk --dump-config`; exit 0. This produces resolved profile composition without mounting plugin runtime.
- SDK initialize-only handshake result: `{'serverInfo': {'name': 'deepseek-harness-sdk-runtime', 'version': '0.0.1'}}`
- Resolved tool provider rows (all disabled):
  - `tool-plugin-manager`: disabled=true
  - `tool-working-directory`: disabled=true
  - `tool-bash`: disabled=true
  - `tool-pwsh`: disabled=true
  - `tool-jobs`: disabled=true
  - `tool-fs`: disabled=true
  - `tool-fs-search`: disabled=true
  - `tool-skill`: disabled=true
  - `tool-subagent-control`: disabled=true
  - `tool-subagent-list-agents`: disabled=true
  - `tool-subagent`: disabled=true
  - `tool-subagent-fork`: disabled=true
  - `tool-workflow`: disabled=true
  - `tool-result-pruner`: disabled=true
  - `tool-todo`: disabled=true
  - `tool-goal`: disabled=true
  - `tool-web`: disabled=true
  - `mcp-resources`: disabled=true

The full shipped base profile inventory includes all `tool-*` rows listed above; `mcp-resources` was explicitly disabled. The `tools` row is the registry/aggregator service, not a provider. SDK protocol source `dsh-sdk-jsonrpc-server/lib/index.js`, `handleRequest` lines 275-300, has no tools-list method; `initialize()` lines 120-146 returns only serverInfo. The successful handshake confirms the patched profile boots through initialization.

## Material-understanding role

- Separate temporary DSH_HOME: `/private/var/folders/tz/t_bv89vn2fj208mxl1h5c2xh0000gn/T/dsh-material-policy-782ld8lk`
- `dsh --profile sdk --dump-config`: exit 0. Effective sandbox row:

```yaml
- id: sandbox-policy
  name: '@deepseek-ai/dsh-sandbox-policy'
  config:
    mode: read-only
    workspaceRoot: .
# == @deepseek-ai/dsh-base
```

`tool-fs` and `tool-fs-search` remain enabled; shell, web, subagent, jobs and external action providers are disabled. Office sidecar file effects were not executed or proven read-only.

## Evidence boundary

Effective configuration dump + successful initialize handshake confirms the profile patch was accepted and loaded into the DSH startup composition. SDK has no tool roster enumeration endpoint, so no per-agent registry response can be cited. MCP tool providers are absent from the shipped SDK/base rows; `mcp-resources` is disabled. Any additional third-party profile plugin is outside this fresh-home composition.

## Material role initialize-only regression and correction

- Initial bounded SDK handshake with the generated relative `workspaceRoot: .` did not return before the 35-second client timeout; no session prompt was sent.
- Static source check found `dsh-sandbox-policy/lib/index.js`: `resolveWorkspaceRoot(path)` rejects non-absolute roots, while `SandboxPolicyService.Config` requires `workspaceRoot` and constructor calls `resolveWorkspaceRoot(config.workspaceRoot ?? process.cwd())`.
- Corrected `prepare_tool_policy(dsh_home, role, workspace_root)` to emit a resolved absolute workspace path. Repeated initialize-only handshake using current API settings/model and a fresh private home succeeded in 0.304 seconds with `serverInfo={name: deepseek-harness-sdk-runtime, version: 0.0.1}`.
- No model prompt, inference, or billing call occurred. The earlier timeout and corrected success both happened before any session/prompt request; no original UNKNOWN run was restarted.
- Evidence boundary: no raw stderr lines were saved, so the runtime startup diagnostic is inferred from the invalid absolute-path contract plus success after the single path correction. Captured output contained only the handshake result and elapsed time.
