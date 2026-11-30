# 变更影响记录：评分方案按题号网格展示

任务 ID / 功能 ID：DEV-35 / FEAT-DRAFT-FIRST
实际分支、HEAD、未提交修改：`main` @ `5dca92db`；`apps/web/src/pages/conversation/` 在本地为未跟踪目录，本次在其内新增/修改前端文件；工作区另有此前会话遗留的未提交修改，未触碰。
本次要改变的用户行为：分值与检查页的评分方案不再逐条显示题干摘要，而是按初稿目录的章节题号网格显示题号与分值；待应用提案单独标注目标总分并只保留一个应用按钮；已应用状态显示服务端合计并保留题号定位。
本次明确不改变的行为：模型提示、评分合同、计分规则、数据库结构、生成/申请/应用接口、Word/PDF 导出与预览、其他页面。

## 实际影响

- 直接修改的模块与文件：`paperOutline.ts`(新)、`scoringGrid.ts`(新)、`scoringGrid.css`(新)、`ScoringNumberGrid.tsx`(新)、`ScoringProposalSummary.tsx`、`PaperOperationPanel.tsx`、`DraftScoringStage.tsx`、`DraftQuestionOutline.tsx`。
- 调用方、共享 schema、依赖和依赖方：检查页 `DraftScoringStage`；编辑/定稿面板 `PaperOperationPanel`；初稿目录与评分网格共用 `paperOutline` 的章节/题目顺序；评分合计与格式化复用 `lib/scoring.ts` 的 `formatScoreX100`。未改 `contracts/` 与后端。
- 新增/删除/重命名路径，脚本未映射内容：新增 4 个前端模块与 1 个验收目录；无删除、无重命名。
- 数据迁移、兼容、模型/Skill/工具权限、成本影响：无迁移；兼容直接 `plan` 与 `{ plan }` 包装的评分提案；API 在未设置评分时返回 `revision=0` 的空计划，前端视为未应用；不调用模型，无计费影响。
- 应保持的回归行为及编号：初稿目录章节顺序与题号选中、AI 改卷入口与只读禁用、已应用题号点击定位、申请/调整评分方案按钮、`tests/frontend_draft_workspace.test.mjs` 覆盖的面板行为。

## 验证计划与执行结果

| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 前端构建 | 确认新模块类型与打包 | `cd apps/web && npm run build`（tsc 5.7 + vite 6.4） | PASS | 构建输出，1937 modules |
| 行数门禁 | 单文件 ≤200 行 | `.venv/bin/python tools/check_code_lines.py` | PASS | 0 files exceed |
| 教师当前待应用提案 | 截图样例的真实数据与显示 | `.venv/bin/python acceptance-runs/scoring-number-grid-20261118/browser_check.py`（1440×1000） | PASS | [pending-proposal.png](pending-proposal.png)、[browser-result.json](browser-result.json) |
| 已应用方案与小问定位 | 历史已应用格式、点击定位 | 同上（会话 `1c790b30…`） | PASS | [applied-existing.png](applied-existing.png) |
| 应用 + 刷新 | 应用动作、服务端合计与持久化 | 同上（专用克隆会话） | PASS | [apply-after.png](apply-after.png)、[apply-refresh.png](apply-refresh.png) |
| 已应用 + 待应用同页 | 不提前覆盖已应用数据 | 同上（专用克隆会话） | PASS | [dual-applied-pending.png](dual-applied-pending.png) |
| 特殊分值显示 | 多题共享/附加/待定/无题号/小数/零分 | 同上（合成提案） | PASS | [edge-merged-bonus.png](edge-merged-bonus.png) |
| 初稿编辑与 AI 改卷回归 | 共用取数后目录与选中不受影响 | 同上 | PASS | 浏览器结果与报告 |
| 前端组件测试 | 目录与面板既有行为 | `node --test tests/frontend_draft_workspace.test.mjs` | PASS 4/4 | 报告 |
| 前端组件测试（既有失败） | 目录根组件加载 | `node --test tests/frontend_draft_roots.test.mjs` | FAIL（既有 gsap 覆盖缺失） | 报告“自动化”一节，未放宽 |
| 记录闭环 | 任务/交接/证据一致 | `project_memory.py status --write`、`finish --task DEV-35` | PASS | 交接 `DEV-35--scoring-number-grid-20261118.yaml` |

## 决策与恢复

批准变更记录：2026-11-18 用户提交 `docs/plans/2026-11-18-scoring-number-grid-handoff.md` 并要求实施；本轮只改展示，不重新出题、不调用模型。
失败后的恢复步骤/不可逆影响：前端文件未提交，回滚只需还原上述文件；未写数据库结构与教师数据。验收克隆会话因初稿修订 append-only 保留在本地库，标题已标记「评分网格验收临时会话」。
尚未确认的风险和下一动作：真实模型新提案、非教师只读角色、窄屏（按现行规则不测）与 Notion 同步未覆盖；等待用户核对教师当前提案的实际显示。
