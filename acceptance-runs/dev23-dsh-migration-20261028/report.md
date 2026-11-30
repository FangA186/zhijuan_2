# DEV-23 dsh 迁移 · P0/P1 离线证据

日期：2026-10-29。范围：Hermes → DeepSeek Harness 迁移的 P0（版本锁定/能力矩阵）与 P1（中立合同/dsh 适配器/校验模块中立化）。**不含**真实模型、浏览器、真实文件与整卷验收。

## 实测通过的 P0 探针

- `dsh --profile sdk` 子进程启动，stdio newline JSON-RPC。
- `initialize` → `{"serverInfo":{"name":"deepseek-harness-sdk-runtime","version":"0.0.1"}}`。
- `shutdown` → `{}`，进程 rc=0，stderr 空，独立 `DSH_HOME/profiles/sdk` 建立。
- 方法/通知集来自锁定版本源码（`dsh-sdk-jsonrpc-server`、`dsh-sdk-protocol`）：7 个客户端请求 + 4 个通知；无逐 prompt cancel。

## 定向单测

- `tests/test_dsh_adapter.py`：8/8 通过（引擎门禁、截止/取消快路径、scoped 提示、视觉拒绝、turn tracker）。
- 校验/适配器定向批次：38/38 通过（`test_author_output_normalization`、`test_workbench_argument_envelope`、`test_workbench_final_payload`、`test_candidate_integrity`、`test_scoring_modes`、`test_solver_output`、`test_validators`、`test_dsh_adapter` 等）。

## 离线全套（`tools/run_unittests.py`）

- 报告：`baseline-unit.json`；`tests_run=1959`，`failures=55`，`errors=38`，`skipped=4`，`status=FAIL`。
- 结论：该 FAIL 为**既有基线失败**，非本次改动引入。抽样分类：
  - provider 期望漂移：`test_hermes_runs_transport`（`provider='deepseek'` vs 现网 `custom:totokens`）、`test_template_search_final_contract`。
  - 缺失/改名工具：`test_activity_stream`（`tools.live_budget_stream.output_chunks` 不存在）。
  - 业务/日期漂移：`test_template_completion_deadline`（固定 2026-10-19 已过期）、`test_generation_workflow_helpers`、`test_structure_local_closeout`、`test_split_imports`（fixture 缺 `status`）。
  - 未设置隔离 env：`test_blind_isolation`（`HERMES_SOLVER_MODEL_ID` 未设）。
- 全部 traceback 均不引用 `services/agent_runtime`、`validation.final_payload`、`validation.schema_validator`；无新增导入失败。
- 因此本报告不把整套标记为通过，也不作为产品验收。

## 续：中立 get_terminal 与恢复路径解耦

- `AgentExecutor.get_terminal(run_ref)` 新增；dsh 由 `session_log.py` 重放自有事件 JSONL（`assistant/message`/`turn/end`），Hermes 由 `/v1/runs/{id}` GET 实现。
- `services/exam/student_result_recovery.py` 与 `services/worker/planning_reconciliation.py` 改用 `agent.get_terminal(...)`，不再直接访问 `_transport`；对应测试改为断言只读 `get_terminal` 且 `run_stage` 未被调用。
- 定向测试 50/50 通过（dsh 适配器、规划取消对账、学生结果恢复、工作台控制/结构保留/终端成本/模板解析对账/原生绑定/规划修复）。

## 续：盲解与比较模块中立化

- `blind_runtime`、`comparator`、`solver_output` 迁至 `services/agent_runtime/validation/`，旧路径保留薄 shim。
- `services/exam/question_review.py` 改走中立盲解/比较模块；`BlindSolverRuntime.run_blind_solve` 改为经 `run_stage` 调用（不再绑定 Hermes 专属 `execute_solver_role`）。
- `test_validators`、`test_solver_output`、`test_dsh_adapter` 通过；`test_blind_isolation` 仅既有 `HERMES_SOLVER_MODEL_ID` 未设的 env 失败（非本次引入）。

## 续：工作台/模板终态读取解耦

- `completion_runtime`、`command_runtime`、`semantic_rebind_feedback`、`structure_repair`、`template_documents._reconcile_chunk` 改为 `adapter.get_terminal(...)`，`get_terminal` 增加可选 `timeout` 以保留原 2s/5s 有界读取。
- 对应测试改为断言只读 `get_terminal` 且 `run_stage` 未被调用；`ReadOnlyTransport` 增加 `get_terminal` 记录。
- 112 项定向批次：3 失败 + 1 错误，均为既有基线（`template_completion_deadline` 日期/worker 逻辑、`semantic_rebind_feedback` 版本 3≠2、`template_documents` 假 repo 缺 dsn），无本次引入。
- 剩余 `_transport` 引用 12 处（5 文件），均为 `base_url` 隔离比对、404 可证未派发、或已停用检索。

## 续：中立隔离能力与 404 终态

- `AgentExecutor.require_isolated(role)`：Hermes 以专用 parser/solver 网关与 env 证明；dsh 因独立子进程/`DSH_HOME`/工作区直接通过。`TemplateParserRuntime`、`TemplateStructureRuntime` 改用该能力，不再读 `_transport.base_url`。
- `get_terminal` 增加 `not_found` 信号：Hermes 仅在上游 404 且 `error.code=run_not_found` 时返回 `status=not_found`；`structure_runtime.reconcile` 据此保留 `HERMES_RECONCILED_RUN_NOT_FOUND`，不把 404 与网络错误混为 UNKNOWN。
- `control_reconcile` 改为 `adapter.get_terminal(run_id)`，去掉按 phase 选 transport。
- 133 项定向批次：仅 2 项既有失败（假 repo 缺 dsn、语义版本 3≠2），无本次引入。
- 生产传输耦合降至 **2 个文件**（`semantic_terminal`、`semantic_retry_evidence`，依赖 Hermes 响应字段与持久证据标签）+ 已停用检索。

## 续：语义证据路径迁 get_terminal

- `semantic_terminal.py`、`semantic_retry_evidence.py` 改为 `adapter.get_terminal(...)`（后者保留 `timeout=2.0`）。
- 行为保持：Hermes 终端含 `model`/`interrupted`/`error` 时证据照旧成立；dsh 终端缺这些字段时**拒绝关闭**（保持 RECONCILING/UNKNOWN），不伪造语义失败证据。
- 持久证据标签 `hermes_native_get`/`/v1/runs/...` 暂保留，作为历史兼容标签；后续若 dsh 需产出同形证据再扩展终端映射。
- 对应测试改为断言 `get_terminal`；148 项定向批次仅 2 项既有失败。
- 启用角色的生产代码已无 `adapter._transport` 直连；仅余已禁用的在线检索 `template_search/hermes_runtime.py`。

## 续：P2 材料授权 staging 与隔离回归

- `AgentRequest` 增加 `material_paths`（仅本任务授权文件）。`materials.stage_materials` 在隔离工作区内校验路径必须位于配置根目录（默认 `uploads/`），复制为 `0444` 只读，且**只把工作区相对路径写入提示**，不把文件字节塞进 prompt。
- `DshAgentAdapter` 每次派发新建独立 `dsh-ws-*` 工作区与 `dsh-*` `DSH_HOME`；`require_isolated("solver")` 为结构性通过。
- 新增离线测试：越界路径/缺失文件被拒、材料只读、提示只列路径、两次派发 home 不同、盲解递归拒绝私有字段。
- dsh 单测 15/15；151 项定向批次仅 2 项既有失败；200 行门禁 0 超限。

## 续：P4 切换机制（默认仍 Hermes）

- 五个运行时入口改为 `get_agent_runner(settings.agent_engine)`：`QuestionService.get_adapter()`、`TemplateParserRuntime`、`TemplateStructureRuntime`、WorkbenchCommandRuntime、ControlReconcile。
- `settings.agent_engine` 默认 `hermes`（保持现有行为）；`ZHIJUAN_AGENT_ENGINE=deepseek_harness` 为显式可回滚开关；工厂不接受未知引擎、不跨引擎回退。
- 新增 `tests/test_agent_runtime_engine.py`：显式选择、默认仍 legacy、env 开关可切；dsh 适配器 + 引擎测试 18/18。
- 切换/回滚步骤见 [DSH 切换运行手册](../../docs/plans/2026-10-28-DSH-cutover-runbook.md)。**未做真实运行，默认值不切换。**

## 续：真实 dsh SDK 传输冒烟（无计费）

- 新增 `tests/integration/test_dsh_sdk_transport.py`，对真实 `dsh --profile sdk` 子进程验证（无模型轮、无计费）：
  - `initialize` 返回 `serverInfo.name=deepseek-harness-sdk-runtime`；
  - `session/working-directory/get` 对未知会话返回 `{cwd}` 且**不启动模型轮**；
  - `session/resume` 对不存在会话**拒绝**、不创建替代；
  - `shutdown` 正常退出。
- 无 dsh 可执行文件时自动 skip；本机实跑 2/2 通过。
- 顺带修复子进程管道未关闭的 ResourceWarning。
- `tests/test_dsh_adapter.py` 15/15；真实传输 2/2；200 行门禁 0 超限。

## 续：全角色覆盖与 terminal 映射中立化

- `terminal_failure` 迁至 `services/agent_runtime/validation/terminal.py`，`run_stream` 保留转发；`completion_runtime` 改走中立导入。
- 新增 `RoleCoverageTests`：遍历 14 个启用角色，逐一断言 Skill 加载、`Role:` 行与输出契约生成成功（无模型轮）。
- 31 项相关测试通过；155 项定向批次仅 2 项既有失败；200 行门禁 0 超限。

## 真实 dsh 运行（用户已授权计费，2026-10-29）

- 授权：用户明确回复“授权”。模型 `deepseek-flash`，`deepseek-official` Messages 传输，端点 `https://api.deepseek.com/anthropic`（dsh 默认，未覆盖）。
- solver 真实运行 `dsh-real-solver-1793208669`：`turn/end` 终态 `completed`；真实 usage `inputTokens=203, outputTokens=1035, totalTokens=10838`；解码 `derived_answer="2"`、`selected_option_ids=["A"]`；耗时约 8.8s。
- 私有事件日志（含模型推理）只保存在本机 `.runtime/dsh-real-run-20261029/`，未复制到本报告。
- 关键修正（已落代码）：
  1. usage 在 `assistant/message.data.usage` 且为 camelCase → `usage.normalize_usage` 归一化为账本字段；
  2. 最终文本只取 `type=text` 块，排除 `reasoning`；
  3. 模型可能用 ```json 围栏 → `strip_json_fence` 单层剥离，纯文本仍判无效；
  4. `max-tokens` 截断终态为 failed，不得当成功；
  5. dsh Messages 端点须为 `https://api.deepseek.com/anthropic`，误传 `https://api.deepseek.com` 会 404。
- 未仍完成：author/parser/planner 等其余角色的真实运行、真实 DOCX/PDF/Office、浏览器与整卷成卷。默认引擎仍为 `hermes`，未切换。

## 真实取消（用户已授权，2026-10-29）

- `dsh-real-cancel-1793208804`：派发 1.2s 后调用 `adapter.cancel` → 子进程终止；`run_stage` 返回 `CANCELLED / DSH_CANCELLED`；`get_terminal` 返回 `None`（无提交终态）。
- 修正：`_wait` 之前只认调用方回调，不认 `adapter.cancel` 写入的 `_cancelled`，导致取消被判 `UNKNOWN/DSH_TERMINAL_UNKNOWN`；现两者都认，且“取消后迟到终态”仍返回 `UNKNOWN/DSH_STOP_PENDING`，不应用迟到结果。
- 新增离线测试覆盖：取消无终态→CANCELLED、adapter.cancel 无回调→CANCELLED、迟到终态→UNKNOWN。

## 真实文件读取（用户指定 DOCX/PDF，2026-10-29）

- 文件：`shijuan/2026年湖南省中考.docx`、`/Users/fangzengxing/Downloads/学生试卷 (3).pdf`；复制到受控材料根 `uploads/dsh-file-test-20261029/`（原件未改），只读进入隔离工作区。
- 方式：dsh `--profile sdk` + `DSH_PRIMARY_RUNTIME`（启用 office 技能/工作区依赖），模型自行调用工具读取。
- 模型输出：`{"docx":{"title":"2026年湖南省初中学业水平考试","subject":"英语","tables":4},"pdf":{"title":"九年级化学素养训练（二）测试卷","pages":6}}`。
- 与本地真值逐项一致（标题/学科/表格数/PDF 标题/页数）；`tool/call` 10 次、`tool/result` 10 次；终态 `completed`；usage `inputTokens=190/outputTokens=166/totalTokens=15588`；约 18.4s。
- 原始事件（含工具参数与模型推理）只留本机 `.runtime/dsh-file-run-20261029/`，未复制进仓库。

## 生产工厂路径验证（补证，2026-10-29）

- 此前真实运行均**直接实例化** `DshAgentAdapter`/`DshJsonRpcClient`，绕过了 `settings.agent_engine`；因此“测了 dsh”与“默认仍是 hermes”并不矛盾，但确实没验证工厂切换路径。
- 补证：`ZHIJUAN_AGENT_ENGINE=deepseek_harness` → `settings.agent_engine=deepseek_harness` → `QuestionService.get_adapter()` 返回 `DshAgentAdapter`；经该工厂适配器真实 solver 运行 `dsh-factory-solver-1793209715` 返回 `SUCCEEDED`，`derived_answer="4"`，usage `233/2193/11898`，终态 completed。
- 修正：`DshAgentAdapter` 未显式传 key 时回退 `ZHIJUAN_DSH_API_KEY` 或 `DEEPSEEK_API_KEY`，否则工厂创建的 dsh 适配器无密钥。

## 默认切换为 dsh 与 author 真实运行（2026-10-29）

- 用户要求“走 dsh”：`settings.agent_engine` 默认改为 `deepseek_harness`；`ZHIJUAN_AGENT_ENGINE=hermes` 为显式回滚。
- 工厂路径：`QuestionService.get_adapter()` 默认返回 `DshAgentAdapter`。
- author 真实运行 `dsh-author-1793209895`（经工厂）：`SUCCEEDED`，payload `public/private`，usage `3419/511/11098`，终态 completed，约 3.7s。
- 首次 author 尝试失败（`rubric.minItems`），原因是测试模板漏了 `scoring_mode: exclusive`（生产 `_leaf_skeleton` 会带该字段）；补上后通过。属测试模板问题，非代码缺陷。
- 真实 solver 工厂运行 `dsh-factory-solver-1793209715`：`SUCCEEDED`，`derived_answer="4"`，usage `233/2193/11898`。
- 修正：`DshAgentAdapter` 未显式传 key 时回退 `ZHIJUAN_DSH_API_KEY` 或 `DEEPSEEK_API_KEY`。

## 未验证（明确）

真实模型整轮、usage/账本归属、取消迟到对账、文件/Office 读取、盲解隔离回归、浏览器与整卷成卷均未执行；需计费授权与真实环境。

## 整卷生成推进（2026-10-29，进行中）

- 主运行时切换到 dsh 后重启（API 8000 / worker / scheduler），`/health` 显示 `engine=deepseek_harness`。
- 记账修正：`attach_budget_receipt` 对 dsh 结果信任 `assistant/message.data.usage`（`source=dsh_events`）；Hermes 结果标记 `engine=hermes`。
- 真实参考卷 `2026年湖南省中考.docx` 经 dsh `template_structure_parser` 解析：**COMPLETED / VALIDATED**（曾因输出 shape/`unresolved` 类型不符失败，已在 prompt 内嵌精确 schema 与 `{field,reason}` 契约修复）。
- `workbench_command` 曾返回 `{command,question}` 被拒，已补 `{operation,reply,arguments_json}` 契约，命令可执行。
- 当前卡点：`requirements/interpret` 运行 6 轮后 **PAUSED**，`error=AI语义复核结果不完整或引用无效，未允许确认`。说明 `requirements_interpreter`/`requirements_reviewer` 的提案与复核契约仍未满足，需要继续修正其输出契约与复核装配。
- 未完成：requirements 确认 → 规划 → 生成 → 学生卷导出。

### 需求理解已 COMPLETED，但确认门禁要求 questions 为空

- `requirements/interpret` 经 6 轮后 **COMPLETED**，产出 61 题、10000 分、整册范围，并给出 `proposal_hash`。
- 但 `result.questions` 有 5 条待确认问题，`services/requirements/confirmation.py` 要求 `questions` 为空才能确认，故 `requirements/confirm` 返回 422。
- 三类问题：(1) 整册 vs 前半册范围需明确；(2) 模板卷头（中考）与“七年级期中”标题冲突；(3) 汇总阶段 payload 只给 source 元数据不带原文，模型无法核对 `source_coverage`，遂拒绝认证。
- 修复方向：汇总阶段把 chunk 候选与全部 source 原文一并下发（或明确指示只合并 chunk coverage），并在 `taught_scope.topics` 给出明确范围与卷头口径。

### 需求理解与确认已通过（2026-10-29）

- 修复三处阻塞后，`requirements/interpret` **COMPLETED 且 questions 为空**：
  1. 汇总阶段下发全部 source 原文（不再剥 `text`）；
  2. 复核阶段一次给全部 source，`assert_reviewed` 覆盖改为集合去重；
  3. `prepare_input` 的 material 改用稳定子集（`id/title/dims`），消除 API 与 worker 因 repo 加载路径不同导致的 `input_hash` 漂移。
- `requirements/confirm` **200**，随后 `template_completion` 后台任务 **COMPLETED**（题型与分值已补齐）。
- 当前卡点：请求生成被拒——`当前规格尚未通过校验，且参考版式未锁定`；`render_fit_report=LAYOUT_UNAVAILABLE`（缺少参考版式，未生成默认排版模板）。
- 下一步：生成/锁定参考版式（native layout）并让规格通过校验，然后 `plan → generate → 导出`。

### 版式锁定/原版式绑定受阻（2026-10-29）

- `reference-layout/prepare` 完成抽取：`REVIEW_REQUIRED`，issues 含 `FONT_SIZE_UNCERTAIN`、`DOCX_PAGINATION_UNVERIFIED`、`35 个正文块无法唯一锚定`；`lock` 要求逐元素 `reviewed` 处置，属人工逐页核对步骤。
- 改走 `native-binding`（authorize_model=true）：模型运行 COMPLETED，但 `compile_initial_binding` 拒绝，诊断 `NATIVE_PRELUDE_CONTEXT_BINDING_REQUIRED`——绑定输出没有把服务侧 prelude 段落/部件按精确 context selector 以 `replace` 绑定。
- 结论：整卷生成当前卡在「参考版式锁定 / 原版式绑定」；需要修 native binding 的 prompt（强制绑定 prelude context）或完成逐元素人工版式核对。

### 原版式绑定重试受阻：dsh 运行/用量未接入 native-binding 作业（2026-10-29）

- 首轮 native-binding 模型成功但编译拒绝（`NATIVE_PRELUDE_CONTEXT_BINDING_REQUIRED`）；已在 prompt 增加「每个 `trusted_context_parts` 必须 replace 精确绑定」规则。
- 重试被 `native_binding_retry.retry_feedback` 拒绝（`旧运行或预算尚未确认`），根因：
  1. dsh 适配器没有写入 `hermes_run_id`/`run_ids`/`usage_runs`（这些字段原本只由 Hermes 代理路径填充）；
  2. 作业里 `native_candidate` 的 digest 与 `native_candidate_sha256` 不一致；
  3. `normalize_usage` 的 `total` 含 cache，而重试校验要求 `prompt+completion==total`。
- 已做：`native_binding_retry`/`native_binding_worker`/`structure_worker` 接受 `dsh_events` 用量来源；`normalize_usage` 把 cache 并入 prompt 以维持 `prompt+completion==total`；prompt 增加 prelude 绑定规则。
- 尚需：把 dsh 的 run id/usage 真正写入 native-binding 作业（并在重试时按 dsh 记录校验），再重跑绑定。

### native-binding 校验链逐项推进（2026-10-29）

- 第 3 次绑定：`NATIVE_COMPOSITE_SELECTOR_INVALID` → 已加组合 selector 规则。
- 第 4 次绑定：`NATIVE_QUESTION_COVERAGE_INCOMPLETE`（组合规则生效）。已加「每个含 `:slot:` 的 `owner_targets` 必须有绑定」规则。
- 记账已正常：每次作业都写入 `hermes_run_id` 与 `usage_runs`（`source=dsh_events`，prompt+completion==total）。
- 校验链顺序：prelude 绑定 → 组合 selector → 题目覆盖 → 资产语义/版式 → manifest。

### native-binding 校验链振荡（2026-10-29）

5 次绑定尝试的拒绝码依次为：

1. `NATIVE_PRELUDE_CONTEXT_BINDING_REQUIRED`
2. `NATIVE_COMPOSITE_SELECTOR_INVALID`
3. `NATIVE_QUESTION_COVERAGE_INCOMPLETE`
4. `NATIVE_INLINE_BINDING_REQUIRED`
5. `NATIVE_QUESTION_COVERAGE_INCOMPLETE`（回退）

每轮均真实调用 dsh（约 5–6 分钟、约 18 万 tokens），已把对应规则逐条写入 prompt。结论：**整篇 61 题、约 15 页的原版式绑定，模型难以在单次输出中同时满足 prelude/组合/覆盖/分段/资产语义全部约束**，全量重生成式重试在覆盖与分段之间振荡，修复环未收敛。

建议下一步改为**有界局部修复**（只补缺失 owner/空分段，保留其余绑定），或改走人工逐元素版式核对（reference-layout lock）路径；两者都比继续全量重试更可控。

### 第 6 次绑定：有界修复尝试导致 prepare 失败，已回退（2026-10-29）

- 尝试在 `native_binding_runtime` 中加入「只补缺失 owner」的有界修复指令，但 `prepare` 抛 `AttributeError`（作业记录 `native_local_diagnostic=AttributeError`），绑定在预处理阶段失败。
- 已回退该有界修复代码，避免阻断后续重试。
- 复核：`check_native_binding` 的 `assert_frozen` 要求会话 `task.id == 作业 id` 且 `workflow/structure` 与冻结值一致；失败后会话 task 指向失败作业，会影响后续冻结校验。

### 视觉输入真跑证据（2026-10-29）

- 目的：证明"上传的补充图片确实会被模型读取"，而不是只进了请求体。
- 做法：用 PIL 生成一张含唯一标识的 PNG（`ZX7391` / `ESSAY MIN 800 WORDS`），经 `services/requirements/vision.py` 转成 `vision_inputs`，用真实 `DshAgentAdapter` 以 `requirements_interpreter` 角色调用。
- 结果：`SUCCEEDED`，usage `10741/4569/15310`，30.3s；模型输出**原样引用**了图内文字：
  - `summary`：`补充图片中可见编号"ZX7391"和字数要求"ESSAY MIN 800 WORDS"（作文不少于800词）`
  - `questions`：`补充图片出现编号"ZX7391"和字数要求"ESSAY MIN 800 WORDS"...请确认是忽略、删除，还是另行新增英语作文题`
- 同时验证契约行为：图片内容没有被伪装成文本证据（`requirements[].evidence` 只引用 `scope:0`），而是落到 `questions` 等教师确认——符合"每条要求必须有原文 quote"的约束。
- 视觉上限已改为可配置：`ZHIJUAN_VISION_MAX_IMAGES`（默认 12）、`ZHIJUAN_VISION_MAX_BYTES`（默认 6000000）、`ZHIJUAN_VISION_MAX_PIXELS`（默认 40000000），`build_vision_blocks` 与模板/需求两条链路共用。
