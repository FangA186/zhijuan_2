# DEV-11 第二次语义重绑 job 6dead88a 对账报告（2026-10-20）

- job：`6dead88a-93fb-4a0e-a452-0250d996c0f3`
- run：`run_0f395f6d63d24bbfb3a30adab09ea8a5`
- 会话：`90d500d0-2e7a-54d9-b98a-9e1150918887`（version 36）
- 执行人：对账子代理；本报告只含本次会话实际执行过的检查，全部为只读查询或项目自带正常对账路径，未伪造任何终态、未清改费用记录、未重发模型调用。
- 依据背景：`docs/plans/2026-10-20-dev11-semantic-v2-handoff.md` §6/§8（第二次任务 native failed、budget 无回执、RESERVED=0）。

## 1. 预算账本核对（只读）

库：`/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite`，全部用 `sqlite3 -readonly` 查询（原始输出见 `budget-ledger-query.txt`）。

1. `SELECT ... FROM reservations WHERE task_ref LIKE '%6dead88a%' OR task_ref LIKE '%0f395f6d%'` → **0 行**。预算侧不存在绑定本任务的任何回执（正向或负向均无）。
2. 状态分布：NOT_DISPATCHED 1、SUCCEEDED 1005、TRUNCATED_OUTPUT 2、UNKNOWN 16；`status='RESERVED'` 计数 **0**（RESERVED=0 核实）。
3. 当日（2026-10-20）仅 1 行：id 1024，`task_ref=workbench-structure-b4cbf898-84b6-4773-9f68-c7fe1861fc5f`（第一次 job，SUCCEEDED，60710 tokens，role `template_semantic_rebind`）。该行 task_ref 明确属于第一次任务，**未归属本任务**。
4. 时间相近核对：账本最新一行为 02:42:09Z；本任务 run 创建于 02:59:30Z（native run `created_at=1792465170` 与 job `created_at=2026-10-20T02:59:30.202964+00:00` 一致）。02:42 之后账本再无任何新行，因此**不存在**"时间相近但无 task_ref"的可疑行，无强行归属风险。
5. 汇总表 `budget`：`zhijuan-workflow-20260922 | calls=1024 | reserved_cny=1024`。

## 2. 正常对账路径执行与结论

### 2.1 任务仓库实际状态（读 PostgreSQL 55432，SELECT only）

`generation_jobs` 快照关键事实（完整见 `job-snapshot.json`）：

- `status=RECONCILING`、`stage=reconciling`、`semantic_rebind=true`、`job_kind=template_parse`、`output_mode=structure_only`
- `hermes_run_id=run_0f395f6d63d24bbfb3a30adab09ea8a5`、`run_ids=[同]`
- `error_code=HERMES_UPSTREAM_RESULT_UNKNOWN`、`usage_status=unknown`
- `reconcile_attempts=72`、`reconcile_auto_poll=false`、`next_reconcile_at=null`（自动轮询已停）

### 2.2 只读证据：native 与预算两侧

- 原生 parser：`GET http://127.0.0.1:8645/v1/runs/run_0f395f6d63d24bbfb3a30adab09ea8a5`（HTTP 200）→ `status=failed`、`completed=false`、`partial=false`、`last_event=run.failed`、`error="HTTP 503: {\"error\":\"strict_schema_unavailable\"}"`（见 `native-run-state.txt`）。
- 预算回执：`GET http://127.0.0.1:8650/internal/receipts?task_ref=workbench-structure-6dead88a-93fb-4a0e-a452-0250d996c0f3` → HTTP 404 `{"error":"receipt_not_found"}`（见 `budget-receipt-404.txt`）。
- 预算容器缺陷只读复现（交接文档给出的命令）：
  `docker exec -w /app zhijuan-workflow-20260922-live-budget-proxy-1 python -c 'from live_budget_responses import output_schema; print(bool(output_schema("template_semantic_rebind")))'`
  → `File "/app/deepseek_json_contract.py", line 74 ... ModuleNotFoundError: No module named 'tools'`（见 `budget-container-repro.txt`）。

### 2.3 正常路径执行

执行项目自带对账入口 `services/template_documents/reconciliation.py:38 reconcile_template_parse_job(job_id, force=True)`（调度器 `services/worker/reconciliation.py:9-10` 走的同一函数；GET-only，模块 docstring 即"GET-only recovery"，全程不会重发模型调用）。执行两次（04:10、04:44），结果一致（见 `reconcile-path-result.json`）：

- job 保持 `RECONCILING`，`error_code=HERMES_UPSTREAM_RESULT_UNKNOWN`，`reconcile_attempts` 72→73→74，`usage_status=unknown`，无终态写入。

**为什么 native failed 仍无法定 FAILED（结构性原因，代码级）：**

1. `_reconcile_structure`（reconciliation.py:94-124）经 `TemplateStructureRuntime.reconcile`（services/workbench/structure_runtime.py:67-89）GET 到 native `status=failed` → 返回 `RunResult("FAILED", ..., "HERMES_RECONCILED_TERMINAL")`。
2. 但该结果随即经过 `TemplateParserRuntime._attach_budget_receipt`（services/template_documents/runtime.py:141-144 → services/hermes_adapter/budget_receipt.py:31-60）：预算回执缺失/不匹配时一律 `_unknown(result)` 降级为 `UNKNOWN/HERMES_UPSTREAM_RESULT_UNKNOWN`（budget_receipt.py:50-53）。
3. 降级后回到 `_reconcile_structure` 第 119 行 `if result.status == "UNKNOWN": return _defer_unknown(...)` → 任务保持 RECONCILING。

**为什么本 run 在预算侧不可能有负向回执（请求顺序决定）：**

- `tools/live_budget_proxy.py`：`prepare()` 先做 schema 门（第 47 行 `prepare_request(body)`；第 54-55 行任何异常 → `503 strict_schema_unavailable`），**发生在 `reserve()`（第 71 行）之前**。本次请求在 schema 门即 503，因此 `reserve` 从未执行 → 账本无行。
- `NOT_DISPATCHED` 负向行只在 `reserve()` 成功后 `bind_receipt` 失败时写入（第 76-79 行）；本次未到该步骤。
- 账本写入只存在于 `reserve`/`record_result`/`bind_receipt` 三条正常路径（tools/live_budget_ledger.py:27-124、tools/live_budget_receipts.py:41-97）；当前仓库没有任何"补录负向回执"的正常工具（检索 tools/ 无此类入口）。

### 2.4 对账结论（明确保留未知）

按任务要求，**不伪造 FAILED/SUCCEEDED**：job 保留在 `RECONCILING`（未知状态），这是当前证据下唯一可辩护的终局——

- 既有事实：native run 已 failed 且错误为上游 503 strict_schema_unavailable（schema 门失败，未到计费调用）；预算侧无任何回执（无正向=无法证明消耗，无负向=正常路径也无法固定 FAILED）。
- **需补齐的证据机制（记录，本次不执行、也无法在只读边界内执行）：**
  1. 修复预算容器 helper 导入/挂载（容器内 `/app/deepseek_json_contract.py:74` 无条件 `from tools.semantic_selector_contract import preserve_patterns`，容器为平铺模块且新 helper 未挂载；仓库侧 `tools/deepseek_json_contract.py:74` 同样写法，相关文件均为用户未提交修改，本代理未改动）。这是防复发的机制，修复后未来任务的 admission 才能正常写回执。
  2. 对**本 run**：预算账本永远不会有回执（正常写入路径从未触发）。在项目提供正式的负向回执补录/审计工具之前，任何手工 INSERT 回执行都属伪造费用记录，禁止。若要最终定 FAILED，需要按项目决策流程（docs/decisions/）由规则维护者登记处置决定并补齐可审计证据，而不是直接改终态。
- **实际影响**：`services/workbench/semantic_rebind.py:62` 会因该原件存在 RECONCILING 任务而拒绝新的语义重绑准入（"该原件已有活动或结果未知的任务"）——这是 AGENTS 不变量"外部结果未知先 RECONCILING 对账，不盲目重发计费调用"的正确保守行为；在预算容器修复并作出处置决定前，不应（也无法）对该模板发起新的语义重绑。

## 3. 会话投影 QUEUED 与任务仓库 RECONCILING 不一致排查

### 3.1 根因

- 会话快照中的 `task` 仅在准入时写一次：`services/workbench/semantic_rebind.py:71` `state['task'] = {'id': ..., 'status': 'QUEUED', 'stage': 'queued', ...}`（准入事务内，见 `_admit`）。
- 语义重绑 job 在 RUNNING/RECONCILING 期间**没有任何写回会话快照的路径**：`structure_worker.py` 的 `StructureFeedback.flush`（services/workbench/structure_feedback.py:168-174）只把 feedback 写进 job 快照；只有终态才写会话（失败 `fail_task`：structure_worker.py:168-170、reconciliation.py:161-168；成功 `save_structure`）。
- 因此存储层 `workbench_sessions.snapshot->task` 停留在准入时的 QUEUED（实测 `version=36, updated_at=2026-10-20 02:59:30.208416+00:00`，`{"id":"6dead88a-...","stage":"queued","status":"QUEUED","progress":0}`）。
- 读取时投影会叠加任务仓库实时状态：`services/workbench/snapshot.py:28-33` 取 `PostgresJobRepository.get_by_job_id` 并用 `project_template_task`（services/workbench/structure_feedback.py:84-101）覆盖 status/stage/error_code/run_id。实测该函数对当前 job 返回 `status=RECONCILING`。

### 3.2 当前实测：对外投影已一致，无需修复

全部只读实测（见 `projection-check.txt`）：

- 真实 `snapshot()`：`task.status=RECONCILING, stage=reconciling, error_code=HERMES_UPSTREAM_RESULT_UNKNOWN`。
- 运行中 API `GET /v1/workbench/sessions/90d500d0-...`（8000 端口）：同样 `RECONCILING`，且带 `run_id`。
- 文件级投影亦有对应处理：`snapshot.py:158` 将 RECONCILING 映射为 `structure_status=RECONCILING`。

**结论**：交接文档所述"会话任务投影显示 QUEUED"是存储快照的准入时残留值（设计上运行中由读时投影覆盖），当前对外可见投影与任务仓库一致；交接写作时刻与现在之间 job 状态字段未变（一直 RECONCILING），差异来自读取面不同（存储快照 vs 读时投影），不是当前活的不一致。

**projectionFixed=false 的理由**：不存在需要修复的对外不一致；存储中间态陈旧是读时覆盖设计的一部分。若要让存储快照在运行中也保持同步，属于对核心对账/准入模块的行为变更（例如仿照 `generation_reconcile.py:50-56, 83-89` 在 `_reconcile_structure` 中写回会话），应由正常开发流程评审后实施，不在本次对账的安全边界内擅自修改。

## 4. 本次实际执行过的命令清单

- `sqlite3 -readonly /tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite`（.tables/.schema/5 组 SELECT）
- `psycopg.connect(...)` SELECT `generation_jobs`、`workbench_sessions`、`workbench_messages`（连接级 `SET default_transaction_read_only = on`）
- `curl GET http://127.0.0.1:8645/v1/runs/run_0f395f6d...`（HTTP 200）
- `curl GET http://127.0.0.1:8650/internal/receipts?task_ref=...`（HTTP 404）
- `curl GET http://127.0.0.1:8000/v1/workbench/sessions/90d500d0-...`（HTTP 200）
- `docker exec ... python -c 'from live_budget_responses import output_schema; ...'`（只读复现）
- `.venv/bin/python -c "from services.template_documents.reconciliation import reconcile_template_parse_job; reconcile_template_parse_job('6dead88a-...', force=True)"`（两次；正常路径，仅写 job 记账字段：reconcile_attempts 72→74、last_reconciled_at、updated_at、version 81→83；无终态写入）
- 源码阅读：generation_reconcile.py、semantic_rebind.py、semantic_rebind_runtime.py、structure_worker.py、structure_runtime.py、reconciliation.py（template_documents）、runtime.py、budget_receipt.py、live_budget_proxy.py、live_budget_ledger.py、live_budget_receipts.py、snapshot.py、repository.py（workbench）、structure_feedback.py、workbench_routes.py、workbench_dispatch.py、reconciliation.py（worker）、jobs.py

## 5. 证据文件索引（本目录）

| 文件 | 内容 |
| --- | --- |
| `budget-ledger-query.txt` | 账本 5 组只读查询原始输出 |
| `job-snapshot.json` | job 6dead88a 任务仓库快照关键字段 |
| `native-run-state.txt` | parser GET run 原始返回 + HTTP 状态 |
| `budget-receipt-404.txt` | 预算回执 404 原始返回 |
| `budget-container-repro.txt` | 预算容器 ModuleNotFoundError 复现输出 |
| `reconcile-path-result.json` | 正常对账路径执行后的 job 状态 |
| `projection-check.txt` | 投影一致性 5 项实测 |

## 6. 边界遵守声明

- 未执行任何 SQL UPDATE/INSERT/DELETE；未触碰预算账本写入；未重发旧 run；未伪造 FAILED/SUCCEEDED 或费用。
- 未改动任何源码；`tools/deepseek_json_contract.py`、`tools/semantic_selector_contract.py`、`tools/live_budget_responses.py` 等均为用户未提交修改，保持原样。
- 唯一写入是正常对账路径自身对 job 记账字段的幂等更新（reconciliation.py `_defer_unknown`），与调度器行为相同。
