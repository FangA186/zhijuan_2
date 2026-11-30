# DEV-21 主区收敛与补齐重试 — 浏览器实测（2026-10-27）

范围：工作台会话 `78848f02-16c5-5098-81a8-20dc3f3ccefe`（题型与分值补齐对账超时、v8）。
目的：验证主区只保留「对话流 + 一张任务状态卡」，要求确认表/参考卷排版/文件重建/重试入口位于右侧导轨面板，并验证补齐失败的一键重试入口。

## 环境
- Web：`http://localhost:3002/`（Vite dev），API `127.0.0.1:8000`（重启后加载新路由）。
- 浏览器：agent-browser 0.35.1（Chrome/CDP），单独会话 `dev21ui-94febd6d655b`。
- 未点击任何会发起模型调用的按钮；`model_calls_triggered=false`。

## 操作与结果
1. 打开会话（桌面 1440×900）。主区仅见消息流与一张 `article[aria-label=任务状态]`；`article` 计数=5（4 条消息 + 1 状态卡）。
2. 状态卡显示「题型与分值补齐未完成」+「重新补齐题型与分值」+「更多操作」，并展示计费与旧运行保留说明。
3. 右侧图标导轨 5 项：任务状态 / 出卷要求 / 文件与版式 / 可用操作 / 模型原始事件。
4. 「出卷要求」面板展示《试卷说明.docx》读取的 4 条要求与范围预填提示；表单在面板内可滚动使用。
5. 「文件与版式」面板展示模板与排版文件、参考卷排版状态与预览下载。
6. 「可用操作」面板包含「重新补齐题型与分值」；「更多操作」按钮可从状态卡打开同一面板。
7. 角色切到审核员：状态卡主按钮 `disabled=true`，提示「仅审核员可查看，不能重发模型调用」；切回教师恢复。
8. 窄屏 390×844：状态卡自动换行；右侧面板 `x=1,width=342`，`document.scrollWidth=390`，无横向溢出。
9. 刷新后状态一致；控制台无 error，页面无异常；网络请求均为 GET 且 200，无失败的 POST。

## 截图
- `desktop-status-card.png`、`desktop-reviewer-readonly.png`
- `desktop-requirements-panel.png`、`desktop-files-panel.png`、`desktop-actions-panel.png`、`desktop-status-panel.png`
- `narrow-390-status-card.png`、`narrow-390-card-scrolled.png`、`narrow-390-requirements-panel.png`

## 负向接口验证（不触发模型）
- `POST /v1/workbench/sessions/{id}/retry-completion` 未授权：422「必须提供Idempotency-Key并明确授权新调用」。
- 过期 If-Match：409「会话版本已变化，请重新读取」。
- 两次请求后会话仍为 v8、任务不变、`workbench_messages` 无 `completion-retry:%` 记录。

## 未覆盖
- 未实际执行模型补齐重试（需计费授权）；仅验证入口、禁用态、投影与路由。
- 未在 Safari/Firefox 验证；未覆盖审核员之外的窄屏交互细节。

## 回归与门禁
- `npx tsc -b --force` 与 `npm run build` 通过（vite 产物正常）。
- 前端 `node --test --test-concurrency=1 tests/frontend_*.test.mjs`：314 项，312 通过；2 项失败均在
  `tests/frontend_template_reconcile.test.mjs`（旧 foolproof 编辑器按钮文案漂移，与本轮目录无关），未改。
- 后端相关：`tests/test_completion_retry.py`、`tests/test_pdf_component_rebase.py` 及补齐/模板投影回归 39 项通过。
- `tools/check_code_lines.py` 0 文件超 200 行；`tools/bug_memory.py check` PASS（246 条）。
- 服务重启后复查：会话 `debug_events=0`、`debug_text` 空；`doctor` 全绿。
