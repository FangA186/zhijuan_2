# 批次 1：全链路破除死锁（入口放行 + 产物解耦 + RECONCILING 解锁）验收报告

依据 [知卷全流程容错、分级兜底与不锁死恢复方案](../../docs/plans/2026-11-19-paper-generation-recovery.md) 实施批次 1。本报告仅记录本轮实际运行并观测到的结果。

## 一、实现范围

1. **材料理解容错与第 0→1 步不锁死**
   - 新增 [recovery.py](../../services/material_understanding/recovery.py)：`normalize_understanding_payload` 对可空字段做结构补全与多余键剥离（不编造非空事实）；`isolated_parser_assist` 对单份附件做故障隔离（单文件格式不支持或解析失败标 `unreadable`，不拖垮其余可读附件与教材/文本要求）。
   - 更新 [runtime.py](../../services/material_understanding/runtime.py)、[sources.py](../../services/material_understanding/sources.py)、[repository.py](../../services/material_understanding/repository.py)、[draft_input.py](../../services/material_understanding/draft_input.py) 与 [material_understanding_routes.py](../../services/api/routes/material_understanding_routes.py)：
     - 二次辅助尝试仍为 `NEEDS_FALLBACK` 且至少存在一份 `read` 来源时保留为 `PARTIAL`；
     - 新增 `UnderstandingRepository.manual_continue` 与 `POST /v1/workbench/sessions/{sid}/preparation/manual-continue`（不依赖后台模型网关，不绕过活动/待核对任务锁），支持忽略损坏附件或跳过 AI 材料理解进入 `MANUAL_OVERRIDE`；
     - `draft_input.prepare` 支持 `COMPLETED / PARTIAL / MANUAL_OVERRIDE`，并在参考 DOCX 损坏时安全降级为 `layout_status=UNSUPPORTED` 而非崩溃。
   - 更新 [preparationState.ts](../../apps/web/src/pages/conversation/preparationState.ts)、[PreparationIssue.tsx](../../apps/web/src/pages/conversation/PreparationIssue.tsx)、[PreparationStage.tsx](../../apps/web/src/pages/conversation/PreparationStage.tsx)：支持 `PARTIAL` / `MANUAL_OVERRIDE`、异常附件提示与「手动填写设置 / 忽略异常附件并手动继续」自动推进至第 1 步。

2. **第 5 步 Word / PDF 产物解耦与预览失败回退**
   - 新增 [layout_pdf_fallback.py](../../services/draft_first/layout_pdf_fallback.py) 并更新 [layout_preview.py](../../services/draft_first/layout_preview.py)、[layout_worker.py](../../services/draft_first/layout_worker.py)、[layout_state.py](../../services/draft_first/layout_state.py)：PDF 转换失败时保留已保存的 Word 预览产物及 `word_ready=true, pdf_ready=false` 状态，同时保持正式 `word_pdf` 定稿的严格双文件门禁。
   - 新增 [PreviewFallbackPaper.tsx](../../apps/web/src/pages/conversation/PreviewFallbackPaper.tsx) 并更新 [finalizeState.ts](../../apps/web/src/pages/conversation/finalizeState.ts)、[FinalizeDocument.tsx](../../apps/web/src/pages/conversation/FinalizeDocument.tsx)、[FinalizePreview.tsx](../../apps/web/src/pages/conversation/FinalizePreview.tsx)、[FinalizeWorkspace.tsx](../../apps/web/src/pages/conversation/FinalizeWorkspace.tsx)：解析真实后端公共错误短句，并在预览失败时提供「重新读取预览」「查看当前题面」「去初稿修改」「改用标准试卷版式」按钮。

3. **`RECONCILING` 终端核对结算与超期归档解锁**
   - 新增 [reconciling_unlock.py](../../services/workbench/reconciling_unlock.py) 并更新 [control_policy.py](../../services/workbench/control_policy.py)、[control_repository.py](../../services/workbench/control_repository.py)、[control_reconcile.py](../../services/workbench/control_reconcile.py)、[workbench_control_routes.py](../../services/api/routes/workbench_control_routes.py)、[repository_jobs.py](../../services/draft_first/repository_jobs.py) 与 [WorkbenchTaskOverlay.tsx](../../apps/web/src/pages/conversation/WorkbenchTaskOverlay.tsx)：
     - 支持非中断态 `RECONCILING` 任务通过只读 `get_terminal` 结算为 `FAILED`（不重放模型）；
     - 仅当单一 `RECONCILING` 任务已过 `deadline_utc`（或 30 分钟宽限期）时允许 `POST /v1/workbench/sessions/{session_id}/reconciling/archive` 将旧运行在 `generation_jobs` 中冻结归档并解锁会话。

## 二、离线测试、构建与门禁（全部在末次编辑后执行通过）

- **Pytest（52 通过 / 0 失败 / 0 跳过，耗时 1.70s）**：
  - 已有回归：`test_material_understanding_runtime.py` (10)、`test_material_interrupt_recovery.py` (4)、`test_layout_adoption_guard.py` (2)、`test_draft_layout_worker.py` (4)、`test_office_error_projection.py` (2)、`test_material_title_prefill.py` (6)、`test_material_difficulty_ratio.py` (6)、`test_draft_difficulty.py` (7)
  - 新增批次 1 测试：`test_batch1_material_fallback.py` (5)、`test_batch1_word_pdf_decoupling.py` (2)、`test_batch1_reconciling_unlock.py` (4)
- **前端单元测试**：
  - `node tests/frontend_material_understanding_state.test.mjs` → PASS
  - `node --test tests/frontend_finalize_workflow.test.mjs tests/frontend_batch1_recovery.test.mjs` → 17/17 通过
- **前端构建与代码门禁**：
  - `cd apps/web && npm run build`（`tsc -b && vite build`）→ 1,938 模块构建通过（1.96s）
  - `.venv/bin/python tools/check_code_lines.py` → `0 maintained files exceed 200 lines`
  - `.venv/bin/python tools/project_memory.py check` → `PASS`（`record_structure_only`）

## 三、本机桌面浏览器实测（PC 端 1440×900）

- **服务环境**：本机重载 `com.zhijuan.local.api` 后 `http://127.0.0.1:8000/readyz` 返回 `READY`（全部 7 项组件 `ok: true`）；前端开发服务 `http://localhost:3000/`。未修改任何历史会话，未触发任何计费 AI 调用。
- **操作角色**：`teacher`（仅测试新建会话 `2dbf530f-73ad-5b7a-89d5-0042ef648ccf`，未测其他角色）。
- **步骤与观察**：
  1. 打开 `http://localhost:3000/`，点击「开始出卷」创建新会话 `?session=2dbf530f-73ad-5b7a-89d5-0042ef648ccf`。
  2. 在第 0 步要求输入框填写「八年级语文期中练习卷，90分钟，满分100分」，「手动填写设置」按钮可见且可点击。
  3. 点击「手动填写设置」后：
     - `POST /v1/workbench/sessions/2dbf530f-73ad-5b7a-89d5-0042ef648ccf/preparation/requirements` 返回 `200`；
     - `POST /v1/workbench/sessions/2dbf530f-73ad-5b7a-89d5-0042ef648ccf/preparation/manual-continue` 返回 `200`；
     - 未发起任何 `understanding` 计费请求；
     - 页面自动跳转至第 1 步「考试设置」（`2 考试设置` 按钮 `aria-current="step"`，`3-6` 步保持禁用）。
  4. 执行浏览器整页刷新（`reload`）后，页面继续停留在第 1 步「考试设置」，无 `[role="alert"]` 错误提示、无 `status >= 400` 失败请求、无控制台错误。详见主机核验截图 [step1-after-manual-continue.png](step1-after-manual-continue.png)。

## 四、未实测与后续边界

- **未在真实浏览器实操的部分**：
  - 第 5 步预览失败回退面板（「查看当前题面」「去初稿修改」「改用标准试卷版式」）及 `RECONCILING` 顶部提示条（「核对状态」「归档待核对任务并解锁」）尚未在浏览器点击真实会话演练，当前仅由后端集成测试、前端单测与 TypeScript 构建覆盖。
  - 真实模型材料理解返回 `PARTIAL`（坏附件 + 好附件混合）及真实 LibreOffice PDF 转换失败场景未用线上模型调用实测。
  - 只读角色权限、WPS 客户端视觉核对、正式定稿与批次 2–4（节点接管与 OOXML 四维校验、生成防错剥离、网关 403 分类、受控 AI 补丁）尚未实施，待后续批次完成。
