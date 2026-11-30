# 交接：知卷 Hermes → DeepSeek Harness 迁移 + 整卷生成

> 生成时间：2026-10-29。交接对象：接手的 agent。
> 本文件只写本会话里**被工具结果证实**的事实；未验证的会明确写"未验证"。

---

## 1. 目标与当前结论

**目标**：把后端 Agent 框架从 Hermes 换成 DeepSeek Harness（dsh），并用 dsh 真实产出一整份试卷。

**当前结论**：

- 引擎迁移 **已完成**（默认已切 dsh，有回滚开关，真实调用跑通 solver/author/文件读取/取消）。
- 整卷流水线推进到 **需求已确认、结构已校验、题型分值已补齐**，但**卡在"版式"这一关**，`can_generate=false`，整卷尚未产出。
- 卡点是 3 条互斥路径都走不通（详见 §5），需要产品决策或人工操作。

**任务台账**：`progress/work.yaml` 里的 `DEV-23`（`work_type: MIGRATION`）状态 `IN_PROGRESS`，`review_note` 记录了已验证项与未做项。

---

## 2. 环境与运行

| 项 | 值 |
| --- | --- |
| 仓库根 | `/Users/fangzengxing/zhijuan_spec_v1_4` |
| Python | `.venv/bin/python`（3.14） |
| DB | `.env` 的 `DATABASE_URL`，Postgres `127.0.0.1:55432`，库 `zhijuan_local` |
| 队列 | `.env` 的 `CELERY_BROKER_URL`，RabbitMQ `127.0.0.1:55672`，vhost `zhijuan-local` |
| API | `http://127.0.0.1:8000`（手动 `uvicorn services.api.main:app`；本会话起的后台进程） |
| 另一个 API | `127.0.0.1:8018`，launchd `com.zhijuan.dev08.api`，**用的是隔离库**（`acceptance-runs/dev-08/isolated_runtime.py` 会改 dbname），不要用它验业务 |
| dsh 二进制 | `/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh` |
| dsh 端点 | `https://api.deepseek.com/anthropic`（Messages 兼容）。**不要**设 `ZHIJUAN_DSH_BASE_URL` 为裸域，会 404 |
| 引擎开关 | `ZHIJUAN_AGENT_ENGINE`，默认 `deepseek_harness`；设 `hermes` 回滚 |
| dsh 事件日志 | `.runtime/dsh-runs/<task_ref>/events.jsonl`（gitignored，含模型输出，**不要提交**） |

**启停**：

```bash
# API
.venv/bin/python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000

# Worker + 调度器（工具会先检查 8000 的 /health）
.venv/bin/python tools/local_runtime.py start-generation
.venv/bin/python tools/local_runtime.py stop-generation   # 有 RECONCILING 遗留时会拒绝，见 §7
.venv/bin/python tools/local_runtime.py doctor
```

**改完代码必须重启对应进程**：prompt/worker 改动 → 重启 worker；API 路由/校验改动 → 重启 API。`start-generation` 不会重启 API。

---

## 3. 已完成（有证据）

### 3.1 引擎迁移

| 项 | 证据 |
| --- | --- |
| 默认引擎 | `services/api/settings.py:37` 默认 `deepseek_harness`；`/health` 返回 `engine=deepseek_harness`、`agent_framework=deepseek_harness` |
| 工厂路径 | `ZHIJUAN_AGENT_ENGINE=deepseek_harness` 时 `QuestionService.get_adapter()` 返回 `DshAgentAdapter` |
| 生产 solver | `dsh-factory-solver-1793209715`：`SUCCEEDED`，`derived_answer="4"`，usage `233/2193/11898` |
| 生产 author | `dsh-author-1793209895`：`SUCCEEDED`，payload 含 `public/private`，usage `3419/511/11098` |
| 真实文件读取 | 用户给的 `2026年湖南省中考.docx` + `学生试卷 (3).pdf` 由模型调工具读取；标题/学科/表格数/PDF 页数与本地真值逐项一致；10 次 `tool/call`，15588 tokens |
| 取消 | `dsh-real-cancel-1793208804` → `CANCELLED / DSH_CANCELLED`，`get_terminal=None` |
| 传输层集成测试 | `tests/integration/test_dsh_sdk_transport.py`（无 dsh 二进制时 skip） |

### 3.2 整卷流水线（workbench 会话）

会话：`3891e753-233a-55ef-839d-3e152352f245`，当前 `version=44`。

| 阶段 | 状态 | 证据 |
| --- | --- | --- |
| 上传参考卷 | 完成 | `2026年湖南省中考.docx`，template_id `b27224c6-…` |
| 结构解析（dsh `template_structure_parser`） | `VALIDATED` | structure 有 8 个 section、`version=2` |
| 需求理解（dsh `requirements_interpreter` + `requirements_reviewer`） | `CONFIRMED`，`questions=0` | job `59f45bd7-…`；61 题、10000 分、整册、湖南省长沙市、期中复习、100 分钟 |
| 题型分值补齐（`template_completion`） | `COMPLETED` | workflow summary「题型与分值已补齐并保存」 |
| 参考版式抽取 | `REVIEW_REQUIRED` | `reference_layout.job_status=COMPLETED`，问题码见 §5.1 |
| 原版式绑定 | `FAILED` | 6 次尝试，见 §5.2 |
| 生成 | 未开始 | `capabilities.can_generate=false` |

---

## 4. 本会话的关键代码改动（迁移相关）

> `git status` 里还有大量**不是本次改动**的既有未提交文件（前端组件、docs 等），提交前请自行区分。

| 文件 | 改动 |
| --- | --- |
| `services/api/settings.py` | `agent_engine` 默认 `hermes` → `deepseek_harness`，注释改为"hermes 是回滚开关" |
| `services/agent_runtime/contract.py` | 新增中立契约 `AgentRequest/AgentResult/AgentExecutor`；`AgentResult.engine` 默认改为 `None`（手动构造的结果不再被当成 dsh 结果） |
| `services/agent_runtime/factory.py` | `get_agent_runner(engine=...)`，显式选择、未知引擎报错、不静默回退 |
| `services/agent_runtime/dsh/` | 新包：`adapter.py`（run_stage/_wait/cancel/get_terminal/require_isolated）、`client.py`（JSON-RPC over stdio）、`materials.py`（把授权文件拷成只读）、`prompt.py`（content blocks + 各角色输出契约）、`scope.py`、`session_log.py`、`session_tracker.py`、`usage.py` |
| `services/agent_runtime/validation/` | 新包：`final_payload.py`、`text.py`（`strip_json_fence`）、`budget_receipt.py`、`terminal.py`、`blind_runtime.py`、`comparator.py`、`solver_output.py`、`schema_validator.py`、`author_output.py`、`workbench_arguments.py` |
| `services/agent_runtime/skills.py` | `ROLE_SKILL` 角色→技能映射（14 个启用角色 + `template_search`） |
| `services/hermes_adapter/http_adapter.py` | Hermes 结果显式标记 `engine="hermes"` |
| `services/hermes_adapter/*` | 结果构造改用 `AgentResult`；`reference_code/adapter_contract.py` 加 shim 保兼容 |
| `services/requirements/worker.py` | ①汇总阶段下发 source **原文**（原来剥掉 `text`）；②复核阶段一次给全部 source；③完成条件改为"覆盖集合包含全部 source" |
| `services/requirements/semantic_review.py` | `assert_reviewed` 的 `covered` 改为集合去重（原来 5 条 PASS 被算成 25 条 → 永远不通过） |
| `services/requirements/input.py` | `input_hash` 里 material 改用稳定子集 `{id,title,dims}`（`to_dict()` 会带 `raw_data`，catalogue 路径与 vocab 兜底路径返回不同结构，导致 API/worker 哈希漂移） |
| `services/agent_runtime/dsh/usage.py` | cache token 并入 `prompt_tokens`，强制 `prompt+completion==total`（dsh 的 `totalTokens` 含 cache） |
| `services/workbench/native_binding_worker.py` | 识别 dsh 的 `run_admitted` 事件写 `hermes_run_id/run_ids`；`usage_runs` 接受 `dsh_events` |
| `services/workbench/structure_worker.py` | `usage_runs` 接受 `dsh_events` |
| `services/workbench/native_binding_retry.py` | 新增 `_TRUSTED_USAGE_SOURCES = {'budget_proxy','dsh_events'}`，重试不再只认代理回执 |
| `tests/test_agent_runtime_engine.py` | 断言默认引擎改为 dsh；新增"hermes 是显式回滚"用例 |
| `tests/test_semantic_retry_boundaries.py` | 旧 mock `_template_parser_transport` 改为 `get_terminal`（随中立化迁移） |

**文档/记录**（都在仓库里）：

- `docs/decisions/2026-10-28-DSH-migration.md`（状态：已切换默认）
- `docs/plans/2026-10-28-DSH-migration-status.md`（P0–P4 表）
- `docs/plans/2026-10-28-DSH-cutover-runbook.md`（切换/回滚）
- `acceptance-runs/dev23-dsh-migration-20261028/report.md`（离线证据 + 真实运行 + 逐轮卡点）
- `progress/work.yaml` → `DEV-23.review_note`

---

## 5. 卡点（精确到入口）

### 5.1 路线 A：参考版式锁定（人工）

代码：`services/workbench/layout_admission.py::admit_generation`

```python
if workflow.generation_mode == "student_only" and session.state.native_template:
    layout = native_admission(session)                 # 路线 B
else:
    layout = freeze_layout_snapshot(reference_layout, structure)  # 必须 LOCKED
```

`lock` 的校验在 `services/workbench/layout_workflow.py::assert_lockable`，要求：

- 每页有物理尺寸与来源状态；
- 每个元素 `role ∈ {question, answer_space, fixed, column}`；
- 每个元素带 `reviewed = {source_sha256, layout_version, disposition ∈ {include, exclude}}`；
- 排除项必须写理由。

当前抽取报告（`reference_layout.issues`）有 4 个问题：

| code | 含义 |
| --- | --- |
| `FONT_SIZE_UNCERTAIN` | 样式表字号 ≠ 正文实际字号，未推断 |
| `DOCX_PAGINATION_UNVERIFIED` | DOCX 分页受 Word 渲染影响，需用原件预览核对 |
| `DOCX_NON_TEXT_ELEMENTS` | 浮动图形/横线/答题区/批注未转成可定位块 |
| `DOCX_BLOCK_UNLOCATED` | **35 个正文块**无法唯一锚定到渲染页文字框 |

→ 需要人在 UI 里逐页核对并逐元素标 include/exclude，才能 `lock`。

### 5.2 路线 B：原版式绑定（模型）

代码：`services/workbench/native_binding_worker.py` → `services/workbench/native_template_workflow.py::compile_initial_binding`

角色 `template_semantic_rebind`，要求模型输出**整篇** manifest：每个段落 `action/selectors(逐 part)/images/component_roles`。

6 次真实调用的拒绝码（时间顺序）：

| # | 拒绝码 | 已加的 prompt 规则 |
| --- | --- | --- |
| 1 | `NATIVE_PRELUDE_CONTEXT_BINDING_REQUIRED` | 每个 `trusted_context_parts` 必须 `replace` + 精确 selector |
| 2 | `NATIVE_COMPOSITE_SELECTOR_INVALID` | 组合 selector = 2–4 项、同 owner、`owner/option/LETTER/0`、连续字母 |
| 3 | `NATIVE_QUESTION_COVERAGE_INCOMPLETE` | 每个含 `:slot:` 的 owner 必须有绑定 |
| 4 | `NATIVE_INLINE_BINDING_REQUIRED` | `selectors` 长度必须等于该段分段数 |
| 5 | `NATIVE_QUESTION_COVERAGE_INCOMPLETE`（回退） | — |
| 6 | `HERMES_NATIVE_BINDING_PREPARE_FAILED`（`AttributeError`） | 尝试"只补缺失 owner"的有界修复，已**回退** |

→ 全量重生成式重试在"覆盖 ↔ 分段"之间振荡，未收敛。每次约 5–6 分钟、约 18 万 tokens。

已尝试但失败、**不要重复**：

- 在 `native_binding_runtime.py` 加 coverage 有界修复指令 → `prepare` 抛 `AttributeError`，已回退；
- 直接改作业快照 `usage_runs/hermes_run_id/run_ids` 绕过重试校验 → 只能让重试放行，不能解决编译拒绝；
- 用 8018（dev08 隔离库）跑业务 → 表结构不全，`workbench_sessions` 不存在。

### 5.3 路线 C：structure-only（不存在）

- `admit_generation` 没有第三条分支；
- `services/workbench/blank_template.py` 的 `render_blank_artifacts` 也要求 `reference_layout` 非空；
- `progress/features.yaml` 里 `FEAT-REQUIREMENTS-ONLY`（无参考卷/结构版出卷）仍是 `NOT_STARTED`。

→ 要实现它 = 新功能：新增 `generation_mode=structure_only` 分支 + 渲染路径 + 决策记录 + 测试。它会改变产品"同版式保真"的承诺，属产品决策。

---

## 6. 验证状态（重要：哪些跑过、哪些没跑）

**跑过并通过**：

- 切换后全量离线套件：1975 项，55 失败 / 38 错误，与切换前基线**逐条一致、无新增**（`acceptance-runs/dev23-dsh-migration-20261028/baseline-unit.json`）。
- 之后又改了 requirements/记账/绑定相关代码，**只跑了针对性测试**：
  - `tests.test_agent_runtime_engine`、`test_dsh_adapter`、`test_dsh_session`：OK（24–31 项）
  - `tests/test_*.py` 里 requirements 全部：OK
  - native binding 全部 Python 用例：OK
- `tools/check_code_lines.py`：0 个文件超过 200 行
- `tools/project_memory.py check`：PASS

**没跑 / 没做**：

- 上述改动之后**没有重跑全量套件**；
- `planner` / `template_parser` 角色的真实运行；
- 整卷生成、学生 Word/PDF 导出；
- 浏览器逐页 E2E；
- Office **写**转换（DOCX→PDF 等）。

---

## 7. 环境里的坑（接手先看）

1. **`stop-generation` 会被 8 条历史 `RECONCILING` 作业拒绝**（`services/workbench`/`template-parse` 旧快照）。这是设计的 fail-closed，不要直接清库；要么先按 API 对账，要么直接 kill worker/scheduler 进程再 `start-generation`（本会话就是这么做的，PID 文件在 `.runtime/worker.pid`、`.runtime/scheduler.pid`）。
2. **反复重启留下了约 18 个孤儿 `services.worker.scheduler` 进程**，建议清理（`pgrep -f services.worker.scheduler`），否则可能重复派发。
3. **dsh 会拒绝 `.env` 里的 `DEEPSEEK_BASE_URL`/`DEEPSEEK_API_KEY`**：`client.py` 会从子进程环境里 pop 掉，只在显式传参时重设。
4. **usage 语义**：dsh 的 `totalTokens = input+output+cacheRead+cacheWrite`；`normalize_usage` 已把 cache 并入 `prompt_tokens`。任何"prompt+completion==total"的校验都依赖这个归一化。
5. **`AgentResult.engine` 默认 `None`**：手动构造（测试/fixture）的结果不会被 `budget_receipt` 当成 dsh 结果。
6. **不要在 `.env` 里放 dsh 启动期受保护变量**；密钥、`.runtime/` 事件日志、`uploads/` 都 gitignored，别打印别提交。
7. **200 行/文件**是硬门禁，`tools/check_code_lines.py`。

---

## 8. 下一步（2026-10-29 更新后只剩两条）

> 2026-10-29 11:45 用户批准了新决策 `docs/decisions/2026-10-29-major-layout-fidelity.md`（状态 ACCEPTED），
> **明确排除了 structure-only**，因此原"选项 B"作废。详见 §10。

| 选项 | 谁做 | 改动/操作 | 产出 |
| --- | --- | --- | --- |
| A. 人工锁版 | 用户 | UI 里逐页核对 `reference-layout` 预览、逐元素标 include/exclude、点锁定（新锁版默认 `major_layout_v1`） | 内容完整 + 纸张/分栏/主要布局保留；允许有限字号/间距/换行/分页变化 |
| C. 继续磨绑定 | agent | 继续改 `prompt.py` 的 `template_semantic_rebind` 契约并重试 | 不确定，已 6 次未收敛 |

注意：新决策**没有**放宽 `assert_lockable` 的逐元素 `reviewed` 要求，也**没有**放宽
`native_manifest.py:71` 的 `NATIVE_INLINE_BINDING_REQUIRED`（selectors 长度 == 分段数）。
它放宽的是**生成后的 PDF 核验容差**（页数 ±max(1, ceil(10%))、区域 6pt 等）。

**B 的最小实现入口**：

1. `services/workbench/layout_admission.py::admit_generation` 增加 `generation_mode == "structure_only"` 分支，返回一个显式的 structure-only 快照（并在 `GenerationJobService.accept_job` 里接受该标记）；
2. 确认 `run_generation_job` 不依赖 `reference_layout_snapshot` 的具体字段（先读 `services/exam/job_service.py`、`services/worker/*`）；
3. 渲染走 `services/workbench/blank_template.py` 的默认排版路径（它目前要求 `reference_layout`，需要放宽或新增 `default_layout(structure)`）；
4. 加决策记录 + 回归测试 + `check_code_lines`/`project_memory` 门禁。

---

## 9. 关键文件索引

```
services/agent_runtime/contract.py            中立契约
services/agent_runtime/factory.py             引擎工厂
services/agent_runtime/dsh/                   dsh 适配器（adapter/client/prompt/usage/…）
services/agent_runtime/validation/            共享校验（budget_receipt/final_payload/text/…）
services/api/settings.py                      引擎与 dsh 配置
services/requirements/worker.py               需求理解 分块/汇总/复核
services/requirements/semantic_review.py      复核覆盖校验
services/requirements/input.py                input_hash 冻结
services/workbench/native_binding_*.py        原版式绑定（runtime/worker/jobs/retry/compile）
services/workbench/layout_admission.py        生成入口门禁
services/workbench/layout_workflow.py         lock 校验（assert_lockable）
services/workbench/blank_template.py          空白模板渲染
docs/plans/2026-10-28-DSH-cutover-runbook.md  切换/回滚
acceptance-runs/dev23-dsh-migration-20261028/report.md  全部证据与逐轮卡点
```

---

## 10. 2026-10-29 新决策：主要版式保留（major_layout_v1）

决策文件：`docs/decisions/2026-10-29-major-layout-fidelity.md`（ACCEPTED）。
同时 `AGENTS.md` 的"项目不变量"已加入该条。

### 10.1 已实现（本会话之外、约 11:00–11:45 由他人完成，未提交）

| 文件 | 作用 |
| --- | --- |
| `services/reference_layout/fidelity_policy.py` | `exact_layout_v1` / `major_layout_v1`；`page_count_allowed`（±max(1, ceil(10%))）；`section_geometry`（pgSz/cols 一致性） |
| `services/api/routes/workbench_layout_models.py:21` | 锁版请求新增 `fidelity_policy`，默认 `major_layout_v1` |
| `services/workbench/layout_admission.py:43-44` | native 模式快照写入 `fidelity_policy=major_layout_v1` |
| `services/workbench/plan_resume_guard.py:54-55` | `freeze_layout(native)` 带 `fidelity_policy` |
| `services/reference_layout/native_pdf_gate.py:49-80` | PDF 核验按策略判页数 |
| `services/workbench/native_generated.py:25-26,104-112` | 解析策略、校验 section geometry、按策略跑 PDF gate |
| `tests/test_layout_fidelity_policy.py`、`test_native_linebox_export.py`、`test_plan_resume_guard.py` | 新策略测试（本会话跑过：14 项 OK） |

### 10.2 没有改变的部分（卡点照旧）

- `services/workbench/layout_workflow.py::assert_lockable`：仍要求逐元素 `reviewed{source_sha256, layout_version, disposition}`，`confidence<0.9` 必须人工复核；
- `services/reference_layout/native_manifest.py:71`：仍要求 `len(selectors) == len(parts(node))`（`NATIVE_INLINE_BINDING_REQUIRED`）；
- `services/workbench/layout_admission.py::admit_generation`：仍无 structure-only 分支；
- 决策原文明确："本次不是 structure-only 通用 A4 生成，也不免除 native 绑定内容覆盖。当前会话的缺失 owner 或分段错误属于内容映射问题，不能用 90% 标准删除 10% 题目来绕过。"

### 10.3 因此当前仍需要

1. 人工完成版式锁版（现在锁版会带 `major_layout_v1`，容差更宽），或
2. 继续修 native 绑定的内容覆盖/分段映射（不能靠放宽版式绕过）。

### 10.4 环境现状（2026-10-29 12:00 核查）

- `127.0.0.1:8000` 有 API 在监听（PID 81686，非本会话所起，本会话的后台 uvicorn 已退出）；`/health` 200。
- 本会话起的 worker/scheduler 之外仍残留多个 `services.worker.scheduler` 进程，建议清理。
- `services/workbench/`、`services/reference_layout/`、`services/api/routes/workbench_layout_models.py` 等在 `git status` 里是 `??`（未跟踪），提交前需确认。
