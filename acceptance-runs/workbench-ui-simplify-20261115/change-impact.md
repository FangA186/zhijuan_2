# 变更影响：工作台顶栏/六步导航简化

实际分支、HEAD、未提交修改：main `5dca92db…`；未提交、未推送，既有未提交修改全部保留。任务 DEV-25（工作台 UI 简化）。

本次改变的用户行为：顶栏不再有“+ 新建试卷”和身份切换；六步导航右侧的“操作与记录”不再用历史时钟图标；工作台固定教师视图。新建试卷仍可从右上角历史侧栏进入。

明确不改变：六步流程内容、Word/PDF 生成、权限与后端身份（仍无服务端身份体系）、历史文件/候选、操作与记录弹窗内的处理记录/任务操作功能。

## 实际影响

- 修改：`WorkbenchTopbar.tsx`（删除 Plus 按钮与角色 select）、`useComposerResume.ts`（角色固定 teacher 并清理旧存储）、`DraftFlowUtilities.tsx`（History → MoreHorizontal）、`workbenchChrome.css`（删 .wb-role）；新增 `tests/frontend_workbench_chrome.test.mjs`。
- 调用方：`ConversationalWorkbench.tsx` 仍传 `state`/`onHistory`，签名未变；`WorkbenchFlow`/`DraftSixStepFlow` 不依赖被删的顶栏元素；`ConversationHistory` 侧栏新建试卷按钮保留。
- 权限：移除前端角色切换后，只读视图无法从 UI 进入；后端未变（本机 local_teacher）。
- 应保持回归：操作与记录弹窗、历史侧栏、刷新、六步导航、构建。

## 验证

- 新测试 4/4；既有 `frontend_draft_utilities` 2/2；构建通过；200 行门禁 0。
- 真实浏览器 1440/390：无 +、无角色下拉、只有 1 个历史按钮、操作记录触发非 History 图标、旧 reviewer 存储刷新后角色 teacher、只读提示 0、历史侧栏含 1 个新建试卷、溢出 0、控制台 0。
- 全量前端 456 项中 37 项既有失败（模块解析/gsap/harness），以改动前 `useWorkbenchRole` 临时还原验证同失败，非本次引入；未改既有用例。

## 决策与恢复

批准依据：用户 2026-11-15 明确要求删除 +、只保留右上角历史、去掉身份切换。恢复方式：回滚这三个 UI 文件即可恢复旧顶栏/导航；无数据迁移、无接口变化、无历史文件改写。未确认风险：审核员视图入口消失（用户明确要求）；无其他。
