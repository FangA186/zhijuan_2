# 工作台顶栏与六步导航简化验收（2026-11-15）

用户要求（2026-11-15 01:57 截图/对话）：
1. 顶栏“+（新建试卷）”按钮点击后会回到第一步，属无意义入口，删除；
2. 历史记录只保留右上角一个，六步导航右侧重复的时钟（“操作与记录”）不再显示为第二个历史入口；
3. 移除右上角身份切换（教师/审核员/管理员）。

未推倒既有功能：新建试卷仍可从右上角“历史试卷”侧栏进入；读写角色内部逻辑保留但工作台固定教师视图（不存在切换入口）。

## 改动

- `apps/web/src/pages/conversation/WorkbenchTopbar.tsx`：删除 `Plus` 新建试卷按钮与 `当前角色视图` select；顶栏只保留“历史试卷”（右）与“重新读取工作台状态”。
- `apps/web/src/pages/conversation/useComposerResume.ts`：`useWorkbenchRole` 固定返回 `teacher` 并在挂载时写回 `workbench-role=teacher`，避免旧会话遗留的 reviewer 选择把页面锁成只读。
- `apps/web/src/pages/conversation/DraftFlowUtilities.tsx`：触发图标由 `History`（时钟）改为 `MoreHorizontal`（…），仍为“操作与记录”（处理记录/任务操作/调试），不再与历史记录混淆。
- `apps/web/src/pages/conversation/workbenchChrome.css`：移除 `.wb-role` 样式。
- 新增 `tests/frontend_workbench_chrome.test.mjs`（4 项）：顶栏无 +/角色切换、仅一处历史；操作记录不是 History 图标；角色固定 teacher；历史侧栏仍保留新建试卷。

## 验证

### 单测/构建

- `node --test tests/frontend_workbench_chrome.test.mjs`：4/4 PASS。
- `node --test tests/frontend_draft_utilities.test.mjs`：2/2 PASS（操作与记录弹窗行为未变）。
- `npm run build --prefix apps/web`：PASS。
- 200 行门禁：0 超限。

全量 `node --test tests/frontend_*.test.mjs` 为 456 项、419 通过、37 失败；失败均为既有测试/加载问题（`Cannot find module './difficultyLevels'`、`Unexpected dependency gsap`、`useComposerResume is not a function` 等），与本次改动无关：将 `useWorkbenchRole` 临时还原为改动前实现后 `frontend_conversation_reconnect` 仍 0/5 失败，证明非本次引入；未删除或放宽任何既有用例。

### 真实浏览器（Playwright Chromium，真实会话 4058bcab）

桌面 1440×900 与窄屏 390×844，均执行“加载页面 → 写入旧 reviewer 角色 → 刷新 → 检查顶栏/侧栏”：

| 检查 | 1440 | 390 |
| --- | --- | --- |
| 顶栏新建试卷按钮（`aria-label=新建试卷`） | 0 | 0 |
| 顶栏角色下拉（`当前角色视图`） | 0 | 0 |
| 历史试卷按钮 | 1 | 1 |
| 刷新按钮 | 1 | 1 |
| “操作与记录”触发（图标非 History） | 1 | 1 |
| 旧 reviewer 写入刷新后实际角色 | teacher | teacher |
| 页面“只读”提示 | 0 | 0 |
| 点击历史试卷 → 侧栏可见 | 是 | 是 |
| 侧栏“新建试卷”按钮（exact） | 1 | 1 |
| 横向溢出 | 0 | 0 |
| 控制台错误 / 失败请求 | 0 / 0 | 0 / 0 |

截图：`1440-topbar.png`、`390-topbar.png`、`1440-history.png`、`390-history.png`；数据 `chrome-acceptance.json`；脚本 `check_chrome.py`。

### 未做/限制

- 身份切换入口移除后，审核员/管理员“只读视图”不再能从工作台进入；前两轮验收中角色禁用证据保留为历史记录，不代表当前 UI 仍有该入口。服务端仍无身份体系（FEAT-AUTH NOT_STARTED），本次未扩大权限。
- 新建试卷从侧栏进入；顶栏不再有 + 入口。
- 浏览器只验证桌面与 390 两种宽度、教师视图；未做触屏原生 WPS 等其他端。

## 记录

- 验收目录 `acceptance-runs/workbench-ui-simplify-20261115/`；变更影响 `change-impact.md`。
- 本次为可见 UI 行为变化，未新增 Bug；沿用 DEV-25 工作记录并追加说明。
