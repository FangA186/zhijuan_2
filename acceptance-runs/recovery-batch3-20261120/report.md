# 批次 3：生成防错、确定性剥离、`PARTIAL` 降级与网关分类验收报告

依据 [知卷全流程容错、分级兜底与不锁死恢复方案](../../docs/plans/2026-11-19-paper-generation-recovery.md) 实施批次 3。本报告仅记录本轮实际编辑、运行并直接观测到的结果。

## 一、实现范围

1. **命题源头规范与白名单确定性剥离（止血顶层卷头导致的整卷重写）**
   - 更新 [SKILL.md](../../skills/draft-author/SKILL.md)（74 行）：在 `DraftGenerationV1` 规则与 `章节标题与可印说明` 小节明确禁止输出顶层非 `section` 节点、卷头身份栏（班级/姓名/学号/考号/学校/得分栏）或整卷通用须知，禁止把卷头与通用须知附加在首个 `section.text` 前。
   - 新增 [generation_normalization.py](../../services/draft_first/generation_normalization.py)（88 行）：实现纯函数 `normalize_authored_candidate`，在至少存在根 `section` 时，按 6 项白名单条件仅剥离无子节点、无资产、无参考合同身份、不含 `_PRIVATE_TEXT`（答案/解析/评分标记）且匹配卷头身份栏/重复卷名/整卷通用须知的顶层 `paragraph`，将剥离记录写入 `stripped_top_notes`（绝不塞入 `section`，防止与原模板卷头及 `DEV-33` 冲突）；孤立题目或真实阅读正文仍保留给 `validate_paper` 严格拦截。
   - 更新 [generation_validation.py](../../services/draft_first/generation_validation.py)（35 行）：在 `prepare_drawings` 后、`normalize_paper` 前调用 `normalize_authored_candidate`，并在返回中附带 `stripped_top_notes`。

2. **候选外置存储、收紧整卷重跑与安全 `PARTIAL` 初稿降级**
   - 新增 [candidate_store.py](../../services/draft_first/candidate_store.py)（73 行）：将原始 AI 候选 JSON 原子写入私有运行目录（受 `ZHIJUAN_DRAFT_CANDIDATE_DIR` 控制，默认 `.runtime/draft-candidates`，`0o700` 目录/`0o600` 文件与符号链接防护），`generation_jobs.snapshot` 仅存轻量 `candidate_ref`（含 `storage_key`、`sha256`、`byte_length`、`node_count`）；`load_candidate` 保持对历史内联 `candidate` 字段的向后兼容。
   - 新增 [generation_policy.py](../../services/draft_first/generation_policy.py)（140 行）：
     - `max_attempts_for('draft_author') = 2`（首生成 + 最多 1 次有界修复；其余轻量角色保持 3）；
     - `error_fingerprint` 与 `should_stop_repair`：同错或重复候选一旦复现立即终止盲目整卷重写；
     - `try_partial_draft` + `handle_validation_failure`：在 `draft_generation` 校验重试耗尽后，仅当候选（当前载荷或最近一版外置候选）能够严格通过 `prepare_drawings` + `normalize_authored_candidate` + `validate_paper`（含 Schema、禁私有泄露、合法树拓扑与资产校验）且至少包含 1 个题目/小题时，标为 `status='PARTIAL'`、把缺口写入 `completeness_issues` 后正常入库放行至第 3 步；含答案泄露或空壳/损毁结构一律拒绝降级并入 `PAUSED`。
   - 更新 [worker.py](../../services/draft_first/worker.py)（186 行）与 [recovery.py](../../services/draft_first/recovery.py)（106 行）：接入 `save_candidate` / `load_candidate`（后续失败返回 `None` 时不覆盖上一轮 `candidate_ref`）、`handle_validation_failure` 与 `stripped_top_notes` 审计留存。

3. **网关 403 配额/鉴权与本地代理鉴权分类穿透**
   - 更新 [live_budget_http_diagnostics.py](../../tools/live_budget_http_diagnostics.py)（138 行）、[live_budget_proxy.py](../../tools/live_budget_proxy.py)（167 行）与 [live_budget_stream.py](../../tools/live_budget_stream.py)（153 行）：扩展 `ERROR_CODES` 配额/余额枚举，在已知 4xx 拒绝返 502 时通过 `public_rejection_payload` 仅透传白名单字段（`upstream_status`、`provider_error_code`、`provider_error_type`），不泄露上游正文。
   - 更新 [provider_proxy.py](../../services/agent_runtime/dsh/provider_proxy.py)（93 行）：本地回环 token 鉴权失败返回结构化 JSON 403（`code='local_proxy_auth_failed'`）并保留 `local_auth` 诊断记录。
   - 更新 [terminal_failure.py](../../services/agent_runtime/dsh/terminal_failure.py)（72 行）与 [adapter.py](../../services/agent_runtime/dsh/adapter.py)（199 行）：准确区分 `DSH_LOCAL_PROXY_AUTH_FAILED`、`DSH_PROVIDER_BALANCE_INSUFFICIENT`（HTTP 402 或 403/502 透传配额余额码）与 `DSH_PROVIDER_AUTH_FAILED`（401 及非配额类 403）。
   - 更新 [failure_messages.py](../../services/agent_runtime/failure_messages.py)（13 行）与 [structure_failure.py](../../services/workbench/structure_failure.py)（98 行）：补充 `DSH_LOCAL_PROXY_AUTH_FAILED` 与 `DSH_PROVIDER_SERVER_ERROR` 文案，并更新 `DSH_PROVIDER_BALANCE_INSUFFICIENT` 为兼容 402/403 的明确提示。

## 二、离线回归测试与代码门禁（全部在末次编辑后运行并观察通过）

- **批次 3 核心及工作流/网关回归（64 通过 / 0 失败 / 耗时 0.156s）**：
  - `.venv/bin/python -m unittest tests.test_batch3_generation_and_gateway tests.test_draft_worker tests.test_draft_generation_difficulty tests.test_draft_difficulty_runtime tests.test_dsh_provider_failures tests.test_dsh_session tests.test_dsh_adapter tests.test_structure_provider_feedback tests.test_live_budget_http_diagnostics` → `Ran 64 tests in 0.156s — OK`
  - 覆盖 [test_batch3_generation_and_gateway.py](../../tests/test_batch3_generation_and_gateway.py)（188 行）：两类顶层卷头/须知离线剥离及 `section` 不重复追加、私有答案标记与非卷头正文反例拒剥、外置候选存储+同错即停（最多 2 次）+失败不覆盖前序候选、安全候选降级 `PARTIAL`（含私有泄露反例）、401/403 配额不足/403 本地代理鉴权及网关 502 白名单透传分类。
- **批次 1 与批次 2 跨批回归（全部通过）**：
  - `.venv/bin/python -m pytest -q tests/test_batch1_material_fallback.py tests/test_batch1_word_pdf_decoupling.py tests/test_batch1_reconciling_unlock.py tests/test_material_title_prefill.py` → `17 passed in 0.88s`
  - `.venv/bin/python -m unittest tests.test_batch2_word_claims_integrity tests.test_word_preview_v2 tests.test_word_inplace_safety` → `Ran 22 tests in 0.765s — OK`
- **代码行数与项目账本门禁**：
  - `.venv/bin/python tools/check_code_lines.py` → `0 maintained files exceed 200 lines`（批次 3 全部新增与修改文件均在 `13–199` 行内）
  - `.venv/bin/python tools/project_memory.py check` → `PASS`（`record_structure_only`）
- **既有历史失败基线对照（按事实记录）**：
  - `tests.test_dsh_provider_proxy` 观测为历史未修复失败：其中 `test_launcher_does_not_turn_iteration_hint_into_http_cap` 因 `services/agent_runtime/dsh/launch.py:33` 对测试夹具 `SimpleNamespace` 读取 `request.input_payload` 报错（与改动前观测一致），`test_real_upstream_rate_limit_is_preserved_without_proxy_retry` 在测试尾段关闭连接时附带记录 `{'stage': 'transport', 'status': 'interrupted'}`；本地代理鉴权 403 拒绝行为已在 `test_rejects_unapproved_path_and_token` 与 `test_batch3_generation_and_gateway` 中通过。
  - `tests/test_live_budget_proxy.py` 等旧 `/v1/chat/completions` 契约测试（修改前基线已与当前 `/responses` 网关迁移存在 32 项预期差异）不在本次回归断言之列；`test_live_budget_responses_eof`、`test_live_budget_sse_*` 与 `test_live_budget_http_diagnostics` 正常通过。

## 三、本机服务重载与范围说明

- 重载前确认本地 `zhijuan_local` 数据库中 `generation_jobs` 的 `QUEUED`/`RUNNING` 数量与 `generation_job_outbox` 未派发记录均为 `0`。
- 平滑重启 Docker 容器 `zhijuan-workflow-20260922-live-budget-proxy-1`（日志连续输出 `budget proxy listening on 0.0.0.0:8650`，无导入或运行错误），并重载 `com.zhijuan.local.api`（PID `21589`）与 `com.zhijuan.local.worker`（PID `21594`）。
- 请求 `GET http://127.0.0.1:8000/readyz` 返回 HTTP `200` 与 `{"status": "READY", ...}`，全部 7 项组件（`database`、`broker`、`worker`、`dispatcher`、`author`、`solver`、`budget`）均为 `ok: true`。
- **前端与计费调用说明**：批次 3 为后端提示词、候选校验/落库与网关错误分类改造，未改动 `apps/web/` 下前端代码，未运行前端构建或桌面浏览器 UI 重测，未触发任何计费模型调用，未提交 Git，也未改动 Notion。
