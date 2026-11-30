# author / solver 网关恢复（2026-11-17）

## 现象

- `/readyz`：`NOT_READY`，`author.ok=false`（无法连接 author 网关）、`solver.ok=false`（无法连接 solver 网关）。
- `127.0.0.1:8644`、`127.0.0.1:8643` 无监听；`docker ps -a` 显示 `...-live-author-hermes-1`、
  `...-live-solver-hermes-1`、`...-live-solver-entry-1` 均为 `Exited (255) 4 天前`。
- 单独 `docker start` 后 solver-entry 立即退出：`ModuleNotFoundError: No module named 'services'`
  （`/app/solver_output.py` 是兼容 shim，导入已迁移的 `services.agent_runtime.validation.solver_output`，
  而容器只挂载了 shim，文件系统没有 `services` 包）。

## 处理

1. `docker start` 恢复 `live-author-hermes`、`live-solver-hermes`、`live-solver-entry`。
2. `infra/workflow-acceptance/compose.yaml` 与 `infra/hermes-solver/compose.yaml` 的 `solver-entry`：
   增加 `PYTHONPATH: /app`，并挂载 `services/agent_runtime/validation/solver_output.py` 到
   `/app/services/agent_runtime/validation/solver_output.py:ro`。
3. 在 `zhijuan-workflow-20260922-live` 项目网络下重建 `solver-entry`（保证能解析 `solver-hermes`）。
4. 顺带恢复模板解析网关 `zhijuan-dev09-template-parser-20261010`（`127.0.0.1:8645`）。

## 验证

- `GET http://127.0.0.1:8644/health` → 200 `{"status":"ok","platform":"hermes-agent"}`
- `GET http://127.0.0.1:8643/internal/readiness`（带应用 key）→ 200
  `{"status":"OK","role":"solver","model":"deepseek-flash","upstream_configured":true}`
- `docker exec ...-solver-entry python -c socket`：`solver-hermes` 解析为 `172.23.0.4`，`:8642` 可连接
- `GET http://127.0.0.1:8000/readyz` → `READY`，`author.ok=true`、`solver.ok=true`，`reason_codes=[]`
- `GET http://127.0.0.1:8645/health` → 200

未触发任何模型调用；恢复后真实出题仍由教师显式发起并产生模型费用。Notion 同步待 MCP 可用时补。
