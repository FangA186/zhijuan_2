# DeepSeek Harness 迁移执行状态

日期：2026-10-29。本文记录 `2026-10-28-deepseek-harness-migration.md` 的实际落地进度，不代替验收。

## 已完成

### P0 冻结与版本锁定

- 决策与能力矩阵：[`docs/decisions/2026-10-28-DSH-migration.md`](../decisions/2026-10-28-DSH-migration.md)。
- 版本锁定：dsh `0.2.1-rc.3`（本机 Electron 宿主 CLI）；SDK 线上协议 `deepseek-harness-sdk-runtime` v0.0.1。
- 实测通过：`dsh --profile sdk` 子进程启动、`initialize` 握手、`shutdown` 干净退出（rc=0，stderr 无污染）；另经真实子进程验证 `session/working-directory/get`（未知会话不触发模型轮）与 `session/resume` 对缺失会话拒绝（`tests/integration/test_dsh_sdk_transport.py`，无计费）。
- 方法/通知集已从锁定源码核验：`initialize`、`session/prompt`、`session/resume`、`session/wait`、`session/working-directory/get|set`、`shutdown`；通知 `session.event`、`session.status`、`subagent.started|finished`。
- 任务登记：`progress/extra-tasks.yaml` → `DEV-23`；`progress/work.yaml` → `IN_PROGRESS`；`project_memory.py check` PASS。

### P1 中立合同与 dsh 适配器

- `services/agent_runtime/contract.py`：`AgentRequest`/`AgentResult`/`AgentExecutor`，新增 `engine`、`engine_version`、`session_id`、`idempotency_key` 字段（尾部带默认值，位置参数兼容）。
- `reference_code/adapter_contract.py`：改为中立合同的向后兼容别名（`RunRequest=AgentRequest`、`RunResult=AgentResult`、`HermesAdapter=AgentExecutor`）。
- `services/agent_runtime/dsh/`：
  - `client.py`：stdio newline JSON-RPC 子进程客户端（`initialize`/`sessionPrompt`/`sessionWait`/`resume`/`shutdown`/`terminate`）。
  - `prompt.py`：Skill + Role + scoped 输出协议 + 输入 JSON；视觉角色编码为 `SdkEncodedImageBlock`（保留原校验）。
  - `session_tracker.py`：`assistant/message` 收集最终文本、`turn/end` 取 `reason.kind`、`session.status` 转发活动；同时把根会话事件落盘。
  - `session_log.py`：每任务事件 JSONL + `read_terminal` 重放，导出与 Hermes `GET /v1/runs/{id}` 同形的 `{run_id,status,completed,partial,output,usage}`。
  - `adapter.py`：每任务独立 `DSH_HOME`+工作区；**取消=进程终止**（无逐 prompt cancel）；非 `completed` 终态一律失败；`get_terminal` 只读重放、不调度模型。
  - `skills.py`：角色→Skill 映射。
  - `factory.py`：`get_agent_runner(engine)`，默认 dsh；`hermes` 仅显式选择。
- `AgentExecutor` 合同增加中立 `get_terminal(run_ref)`；Hermes 侧由 `/v1/runs/{id}` GET 实现，dsh 侧由自有事件日志实现。
- `services/exam/student_result_recovery.py`、`services/worker/planning_reconciliation.py` 改为调用 `agent.get_terminal(...)`，不再直接访问 `_transport`。
- `services/agent_runtime/validation/`：`final_payload`、`schema_validator`、`author_output`、`workbench_arguments`、`text`、`blind_runtime`、`comparator`、`solver_output`、`budget_receipt`、`terminal` 迁至中立位置；`services/hermes_adapter/` 同名文件改为薄再导出 shim；`services/exam/question_review.py` 已改走中立盲解/比较模块。
- 全角色覆盖：`tests/test_dsh_adapter.py::RoleCoverageTests` 遍历 14 个启用角色，确认每个角色都能加载 Skill 并生成含 `Role:` 与输出契约的提示。
- 20 个生产模块的导入改为 `services.agent_runtime.validation.*`（除 `services/hermes_adapter/` 自身）。
- `services/api/health.py` 与 `/health` 改为按 `settings.agent_engine`（默认 `deepseek_harness`）报告 `engine`/`agent`，不再直接实例化 Hermes。
- `services/api/settings.py` 新增 `agent_engine`、`dsh_bin`、`dsh_base_url`、`dsh_api_key`。
- 离线单测 `tests/test_dsh_adapter.py` 8 项通过；校验/适配器定向 38 项通过。

## 未完成（阻塞或未授权）

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 真实模型整轮 | **已执行（solver）** | 2026-10-29 用户授权后，solver 真实运行 `dsh-real-solver-1793208669`：`turn/end=completed`，`assistant/message` 解码得 `derived_answer="2"`、`selected_option_ids=["A"]`；`assistant/message` 与 `turn/end` 事件形状已确认。 |
| 用量/记账映射 | **已确认（solver）** | usage 在 `assistant/message.data.usage`，camelCase（`inputTokens=203/outputTokens=1035/totalTokens=10838/cacheReadTokens=9600`）；已归一化为账本 snake_case。账本代理 `task_ref` 归属仍待接 `ExamTokenBudget` 实测。 |
| 取消/恢复一致性 | **已执行（取消）** | 真实取消 `dsh-real-cancel-1793208804`：`adapter.cancel` 终止子进程后 `run_stage=CANCELLED/DSH_CANCELLED`，`get_terminal=None`；迟到终态仍 `UNKNOWN/DSH_STOP_PENDING`，不应用迟到结果。 |
| P2 文件/Office/隔离 | **已执行（读取）** | 材料按授权清单只读 staging（根目录校验/0444/仅相对路径入提示）。真实 DOCX/PDF 读取已实测：`2026年湖南省中考.docx` 与 `学生试卷 (3).pdf` 由模型自行调用工具读取，标题/学科/表格数/PDF 页数逐项与本地真值一致（`tool/call` 10 次，usage 15588，约 18.4s）。Office 写转换（DOCX→PDF 等）与盲解隔离真实回归未做。 |
| P3 全角色迁移 | 基本完成 | 启用角色已无 `adapter._transport` 直连；终态/隔离/盲解/校验均走中立模块。仅余适配器默认值仍是 `HermesDeepSeekAdapter()`（=P4 切换点）与已禁用的在线检索。 |
| P4 真实验证/切换 | **已切换默认** | 2026-10-29 默认引擎改为 `deepseek_harness`；真实验证覆盖 solver、author（工厂路径）、DOCX/PDF 读取与取消。planner/parser/整卷成卷、浏览器与逐页检查仍未做；Hermes 保留为显式回滚开关。 |

### 真实运行修正（2026-10-29）

- dsh `deepseek-official` 是 **Messages（Anthropic 兼容）** 传输，端点 `https://api.deepseek.com/anthropic`；误传 `https://api.deepseek.com` 会 404。
- usage 为 camelCase，须 `usage.normalize_usage` 归一化；最终文本只取 `type=text` 块，排除 `reasoning`。
- 模型可能用 ```json 围栏包裹；`strip_json_fence` 单层剥离，纯文本仍判无效。
- `max-tokens` 截断终态为 failed，不得当成功。

### 工厂路径与默认值（重要区分）

此前真实运行脚本都**直接实例化** `DshAgentAdapter`/`DshJsonRpcClient`，绕过 `settings.agent_engine`；所以“已用 dsh 验证”与“默认仍 hermes”同时成立。2026-10-29 补证：`ZHIJUAN_AGENT_ENGINE=deepseek_harness` → `settings.agent_engine=deepseek_harness` → `QuestionService.get_adapter()` 返回 `DshAgentAdapter`，并经该工厂适配器真实 solver 运行 `dsh-factory-solver-1793209715` 返回 `SUCCEEDED`（`derived_answer="4"`，usage `233/2193/11898`）。工厂切换路径已通，但默认值仍保持 `hermes`，直到其余角色与整卷验证完成。

### P4 切换机制与清单

运行工厂已接通：`services/exam/question_service.py`、`services/template_documents/runtime.py`、`services/workbench/{command_runtime,structure_runtime,control_reconcile}.py` 均改为 `get_agent_runner(settings.agent_engine)`。

**2026-10-29 已把默认值改为 `deepseek_harness`**（用户要求“走 dsh”），`ZHIJUAN_AGENT_ENGINE=hermes` 是显式回滚开关；切换/回滚步骤见 [`2026-10-28-DSH-cutover-runbook.md`](2026-10-28-DSH-cutover-runbook.md)。

已完成的真实取证：solver、author（经 `QuestionService.get_adapter()` 工厂路径）、真实 DOCX/PDF 读取、取消。仍未做：planner/parser 角色、整卷成卷、浏览器逐页与审批。

### P3 待解耦的传输耦合（准确清单）

已中立化（改用 `get_terminal` 或 `require_isolated`，共解耦 11 处）：`services/exam/student_result_recovery.py`、`services/worker/planning_reconciliation.py`、`services/template_documents/runtime.py`（`_reconcile_chunk` + `require_isolated_profile`）、`services/workbench/completion_runtime.py`、`services/workbench/command_runtime.py`、`services/workbench/semantic_rebind_feedback.py`、`services/workbench/structure_repair.py`、`services/workbench/structure_runtime.py`、`services/workbench/control_reconcile.py`、`services/workbench/semantic_terminal.py`、`services/workbench/semantic_retry_evidence.py`。

`AgentExecutor` 新增 `require_isolated(role)`：Hermes 用专用 parser/solver 网关与 env 证明，dsh 因独立子进程/`DSH_HOME`/工作区直接通过。`get_terminal` 增加 `not_found` 信号：仅当上游 404 且 `error.code=run_not_found` 时返回 `status=not_found`，保留“可证从未派发”的终态语义。

启用角色的生产代码已无 `adapter._transport` 直连。仅余 `services/template_search/hermes_runtime.py`：在线检索按现行状态保持**禁用**（`require_search_enabled()` 门禁），自带 `HermesHttpAdapter` 与容器租约，不属启用角色路径；若将来恢复检索，须先迁到 dsh 再开启。


## 验证现状

- `project_memory.py check`：PASS（结构一致性）。
- `check_code_lines.py`：0 个维护文件超过 200 行。
- 离线全套（`tools/run_unittests.py`）：见 `acceptance-runs/dev23-dsh-migration-20261028/baseline-unit.json`；失败项以既有的 provider 期望（`provider='deepseek'` 对现网 `custom:totokens`）与固定日期失效为主，非本次改动引入；定向 38 项校验/适配器测试通过。
- 浏览器、真实模型、真实文件与整卷：**未验证**。

## 下一步

1. 取得计费授权后，用最小 `solver`/`author` 各一次真实运行核对 usage、终态与取消。
2. 实现 dsh 会话日志 `get_terminal`，解耦 12 个传输耦合文件。
3. 把 `QuestionService.get_adapter()` 切到中立工厂并回归生成路径。
4. P2 文件/Office 与盲解隔离实测；P4 浏览器与整卷验收。
