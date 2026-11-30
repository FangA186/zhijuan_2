# 变更影响记录 · PPT 制作前端对接

任务 ID / 功能 ID：DEV-39 / FEAT-PRESENTATION-GENERATION、FEAT-PPT-SHOWCASE
实际分支、HEAD、未提交修改：`main`，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`，工作区含此前未提交改动（完整保留）。
本次要改变的用户行为：在 `/ppt` 页面接入演示生成表单（主题、参考正文、页数与「生成 PPT」）、计费提示、能力检查、提交锁、断网幂等恢复、五种任务状态展示与顺序轮询、刷新/离开恢复，以及安全的 PPTX 下载。
本次明确不改变的行为：首页居中「新建试卷」与纸张背景、顶栏「PPT 制作」入口、三张静态参考样页不可点击行为、`?example=report` 排序、返回首页、试卷出卷流程与后端代码/数据库。

## 实际影响
- 直接修改的模块与文件：
  - 新增 `apps/web/src/types/presentation.ts`
  - 新增 `apps/web/src/lib/apiPresentations.ts`
  - 新增 `apps/web/src/pages/presentations/presentationState.ts`
  - 新增 `apps/web/src/pages/presentations/presentationSessionStorage.ts`
  - 新增 `apps/web/src/pages/presentations/usePresentationCapabilities.ts`
  - 新增 `apps/web/src/pages/presentations/usePresentationPolling.ts`
  - 新增 `apps/web/src/pages/presentations/usePresentationDownload.ts`
  - 新增 `apps/web/src/pages/presentations/usePresentationJob.ts`
  - 新增 `apps/web/src/pages/presentations/PresentationForm.tsx`
  - 新增 `apps/web/src/pages/presentations/PresentationJobPanel.tsx`
  - 新增 `apps/web/src/pages/presentations/presentationEntry.css`
  - 修改 `apps/web/src/pages/presentations/PresentationEntry.tsx`
  - 新增 `tests/frontend_presentations.test.mjs`
- 调用方、共享 schema、依赖和依赖方：
  - 复用 `apps/web/src/lib/publicError.ts`、`apps/web/src/lib/fileSize.ts`、`apps/web/src/pages/presentations/SlideExamples.tsx`、`apps/web/src/pages/conversation/workbenchTheme.css`；`apps/web/src/main.tsx` 既有 `/ppt` 懒加载路由无需变更。
- 新增/删除/重命名路径，脚本未映射内容：无删除或重命名；全部新增路径已纳入 DEV-39 目标文件。
- 数据迁移、兼容、模型/Skill/工具权限、成本影响：无数据库或后端变更；浏览器侧仅使用当前标签页 `sessionStorage` 键 `zhijuan_presentation_session_v1`，拿到 `job_id` 后即清除临时参考正文；前端不自动触发计费 POST。
- 应保持的回归行为及编号：DEV-36 首页布局与静态样页不可点击、`?example=report` 排序、返回首页；DEV-38 四个接口请求合同与错误解析。

## 验证计划与执行结果
| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 200 行门禁 | 确认新增/修改源码与测试未超 200 物理行 | `.venv/bin/python tools/check_code_lines.py` | PASS (0 超限) | 命令行输出 |
| 前端单测与顶栏回归 | 验证表单校验、URL 拼接、幂等头、409/422 错误、sessionStorage 及顶栏约束 | `node --test tests/frontend_presentations.test.mjs tests/frontend_workbench_chrome.test.mjs` | PASS (11/11) | 命令行输出 |
| 前端生产构建 | 确认 TypeScript 类型检查与 Vite 打包无报错 | `cd apps/web && npm run build` | PASS | 命令行输出 |
| 桌面 Chrome 六场景验收 | 实际浏览器核对首页、样页、校验、连点、断网恢复、五状态、错误分支与离线 PPTX 下载 | Playwright + Chrome `157.0.8103.79` (`1440×900`) | PASS (6/6) | `acceptance-runs/ppt-frontend-20261123/report.md`、`browser-result.json` 及截图 |
| 真实模型计费生成 | 需用户明确确认授权后执行 | 未执行 | NOT_RUN | 留待用户确认 |

## 决策与恢复
批准变更记录：用户 2026-11-23 明确指示按 `docs/plans/2026-11-23-ppt-frontend-handoff.md` 完成 `/ppt` 前端对接与桌面验收，真实计费生成待确认。
失败后的恢复步骤/不可逆影响：纯前端增量变更，无数据迁移或外部副作用；回退只需还原 `PresentationEntry.tsx` 并删除新增的 `presentation*` 文件。
尚未确认的风险和下一动作：待用户确认后使用真实模型执行端到端生成、耗时、费用与内容质量验收。
