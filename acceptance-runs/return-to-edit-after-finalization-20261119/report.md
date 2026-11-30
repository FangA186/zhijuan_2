# 从定稿文件直接返回修改试卷（实施）

2026-11-19 · DEV-25 · 实施范围见 [开发交接方案](../../../docs/plans/2026-11-19-return-to-edit-after-finalization.md)。

## 交付内容

教师下载后要改题，从「定稿文件」首屏即可出发，不必滚到底。

- `apps/web/src/pages/conversation/DraftSixStepFlow.tsx`：把两个语义化回调传给 `FinalizeWorkspace` —— `onBack={() => navigate(4)}`（第 5 步分值）、`onEdit={() => navigate(3)}`（第 4 步初稿编辑）。复用同一 `navigate`，沿用顶部进度导航的选中态、会话步骤记录（`sessionStorage`）与滚动到页首行为。
- `apps/web/src/pages/conversation/FinalizeWorkspace.tsx`：
  - 「定稿文件」标题同行的 `final-heading-actions` 放 **修改试卷**（主按钮，`onEdit`）与 **返回分值设置**（次按钮，`onBack`）；仅在定稿文件视图出现，首屏不滚动可见、键盘可聚焦。
  - 原页脚「返回分值设置」移到该处、避免首尾重复；核对预览视图的页脚仍保留「返回分值设置」，两者都保留「返回核对预览／查看定稿文件」预览切换。
- `apps/web/src/pages/conversation/WorkbenchFlow.tsx`：旧会话流程的 `FinalizeWorkspace` 同样补 `onEdit={() => navigate(2)}`（该流程的初稿编辑步骤）。
- `apps/web/src/pages/conversation/finalizeWorkspace.css`：`.final-heading-actions` 内联按钮样式。

返回不清理确认编号、不还原历史版本、不重发任务；只切步骤和记录。改题沿用现有 `DraftPaperStage` 选题目录 + `PaperOperationPanel` 改题表单，应用走既有 `draftOperation` → `applyDraftProposal` → 后端 `repository_operations`/`apply_edit`，只在教师主动提交时发起修改建议；只读角色仍由下游写权限拦截。

## 验证

- `npm run build`（tsc + vite）通过。
- 前端导航/定稿相关 node 测试 24 例通过（`frontend_finalize_workflow`、`frontend_missing_layout_entry`、`frontend_draft_layout`）。
- 后端改题写入链路既有测试 18 例通过（`test_draft_editor_operation_contract`、`test_draft_fragment_edit`、`test_draft_operation_scope`、`test_question_revisions`、`test_layout_edit_merge`、`test_student_revision`），确认本次改动未破坏现有编辑/建版/冲突/重复提交链路。
- `sixStepState.sixStepAvailable` 对 `index>=3` 返回 `!!paper?.content`，内容存在时第 4/5 步可进入；恢复逻辑复用 `restoreSixStep`，刷新停留在最后选择步骤（无需新写逻辑）。

## 未验证（如实说明）

- **浏览器未实测**：本环境无浏览器自动化且当前模型不能读图，未真正点击「修改试卷／返回分值设置」核对首屏可见性、键盘可达、刷新停留与控制台错误，也未执行「修改一道题→应用→旧定稿失效→新版重新定稿→下载新文件」的端到端写入。故不标页面完成或 APP-E2E。
- 复用应用链路交付证据以既有测试为准；真实会话的改题写入请留给教师本人操作（交接要求：用户当前试卷交本人操作）。
- git 现场：相关文件仍为未跟踪（`services/draft_first/`、`apps/web/src/pages/conversation/` 整体未纳入 HEAD），仅记录本次改动路径。

## 代码路径

- `apps/web/src/pages/conversation/DraftSixStepFlow.tsx`
- `apps/web/src/pages/conversation/FinalizeWorkspace.tsx`
- `apps/web/src/pages/conversation/WorkbenchFlow.tsx`
- `apps/web/src/pages/conversation/finalizeWorkspace.css`