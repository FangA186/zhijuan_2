# 评分方案按题号网格展示（2026-11-18）

依据 [评分方案按题号展示｜前端开发交接](../../docs/plans/2026-11-18-scoring-number-grid-handoff.md) 实施。仅调整展示：未改模型提示、评分合同、数据库与计分规则；未重新出题，未触发计费模型调用。

## 实现

1. **共用目录取数**（[paperOutline.ts](../../apps/web/src/pages/conversation/paperOutline.ts)）
   把章节遍历、题号/父子顺序、章节短标题抽成共用函数；[DraftQuestionOutline.tsx](../../apps/web/src/pages/conversation/DraftQuestionOutline.tsx) 与评分网格共用同一套顺序，评分显示独立。短标题只取首行并去掉末尾已有分值，避免「（47分）47分」。
2. **评分网格数据**（[scoringGrid.ts](../../apps/web/src/pages/conversation/scoringGrid.ts)）
   按节点 ID 把评分项挂到卷面题号：多题共享一项合并为「3、4 共6分」，不平均拆分；小问按父子顺序显示完整题号（如「18（1）」，原始标签无括号时统一补括号）；附加分标「· 附加」；挂在段落等非题号节点的独立评分项进「其他评分项」，无可靠归属时显示短提示或「未关联题号」，不把内部 ID 当题号。分值始终以百分之一分整数计算，空值「待定」、零分「0分」、小数照实显示。
3. **共用网格组件**（[ScoringNumberGrid.tsx](../../apps/web/src/pages/conversation/ScoringNumberGrid.tsx)、[scoringGrid.css](../../apps/web/src/pages/conversation/scoringGrid.css)）
   沿用初稿编辑页的五列浅灰圆角题号格；每格第一行题号、第二行分值；章节显示短标题、当前方案小计和题数，章节间用分隔线。桌面每行五格，末行左对齐。不使用内部滚动框，随页面自然滚动。
4. **待应用与已应用**（[ScoringProposalSummary.tsx](../../apps/web/src/pages/conversation/ScoringProposalSummary.tsx)、[PaperOperationPanel.tsx](../../apps/web/src/pages/conversation/PaperOperationPanel.tsx)、[DraftScoringStage.tsx](../../apps/web/src/pages/conversation/DraftScoringStage.tsx)）
   首次提案到达后，待应用卡片顶部显示「待应用 · 目标总分 100分」，替代空方案的「合计 待确定」；底部只保留一个「应用评分方案」。已有已应用方案时，同一面板分别显示「已应用评分」与待应用预览，未应用前不覆盖已应用数据。已应用题号保留点击定位初稿；待应用格子只用于核对，不可点击。兼容直接 plan 和 `{ plan }` 包装的历史格式。
5. **合计与实际问题**
   已应用状态展示服务端 `calculation.maximum_x100`；待应用按既有规则由可见评分项求和。章节小计只进章标题，不重复计入合计。仅当版本不符、小节/小问小计与逐项合计不一致、合计与目标分不一致或同一题出现重复评分项时，在网格下方显示一行实际问题，沿用现有处理流程。

不改动：模型提示、`contracts/`、数据库、计分函数、导出与 Word 预览。

## 本机实测

环境：仓库 `zhijuan_spec_v1_4`，HEAD `5dca92db`，本地 Vite `http://127.0.0.1:3000` + API `http://127.0.0.1:8000/v1`，桌面 Chrome 1440×1000，教师角色。脚本：[browser_check.py](browser_check.py)，原始结果：[browser-result.json](browser-result.json)。

| 场景 | 结果 |
| --- | --- |
| 教师当前待应用提案（会话 `2e357637…`，内容 v2） | 待应用卡片标题「待应用 · 目标总分 100分」；积累与运用（47分）17题、阅读理解（28分）7题、习作（25分）1题；25 格按 1–25 顺序，第1题6分、第2题2分、第25题25分；合计 100 分；无题干/材料文字；卡片内无二级滚动；只有 1 个「应用评分方案」；无写入请求、无控制台错误（[pending-proposal.png](pending-proposal.png)） |
| 已有已应用方案（会话 `1c790b30…`，内容 v3/评分 v5） | 8 个大题 + 「其他评分项」；「课内阅读」显示 16（1）–16（4），「课外阅读」显示 17（1）–17（5）；第18题27分 + 书写要求2分 = 笔下生花29分；服务端合计 100 分；点击「16（2）」回到初稿编辑并定位该小问；无控制台错误（[applied-existing.png](applied-existing.png)） |
| 应用 + 刷新（专用克隆会话） | 点击唯一「应用评分方案」后待应用卡片消失，同位置显示已应用网格，合计 100 分；仅 1 次 `POST …/scoring-proposals/{id}/apply`，无失败请求；刷新并重新进入检查后仍为已应用三章 17/7/1 题、合计 100 分（[apply-after.png](apply-after.png)、[apply-refresh.png](apply-refresh.png)） |
| 调整已有方案（克隆：已应用 v5 + 待应用） | 同页出现两块网格：标题「已应用评分」与「待应用 · 目标总分 100分」；已应用第1题6分、待应用第1题7分；已应用 26 个格可点击定位，待应用 0 个可点击；已应用数据未被提前覆盖（[dual-applied-pending.png](dual-applied-pending.png)） |
| 特殊显示（合成提案） | 多题共享一项显示「3、4 / 共6分」；附加分显示「5 / 2分 · 附加」；未定分值显示「待定」；无数值章节显示「（待定）」；独立评价项进「其他评分项」并显示「修改后的句子 / 1分」；无题干文字（[edge-merged-bonus.png](edge-merged-bonus.png)） |
| 零分与小数（合成提案） | `350 → 3.5分`、`0 → 0分`、合计 `35.5分`；目标 35.5 分时不出现差额提示 |
| 初稿编辑回归 | 改后目录仍为三章 17/7/1 题，点击题号选中「第2题 · 整道题」，AI 改卷弹窗正常；无控制台错误 |

页面错误/失败请求：均为 0。教师当前待应用提案在测试前后均保持 `PROPOSED`，未应用、未改写。

`browser_check.py` 会自动创建验收克隆（[fixture.py](fixture.py)）。初稿内容与评分修订为 append-only，克隆无法删除，已把标题标记为「评分网格验收临时会话」并保留在本地库；教师会话未被修改。第二次及以后运行会复用同一批克隆，只有应用测试每次新建一个。

## 未测 / 边界

- 另一角色（非教师只读）未做页面实测；代码沿用原有 `draft.readOnly` 禁用逻辑。
- 按 2026-11-16 规则只验桌面，未测窄屏/手机/平板。
- 未测 Word/PDF 下载与定稿导出（本次为展示改动，未触及渲染与导出）。真实模型生成的新评分提案未复测，用的是当前已有提案与本地克隆。
- 章节小计不一致、版本过期、重复评分项只有合成数据渲染证据，未走真实模型或真实过期方案。
- 本次会话无 Notion MCP 连接，Notion 总览与明细卡未同步，待下次同步补录。

## 自动化

```bash
cd apps/web && npm run build            # tsc -b && vite build，通过
.venv/bin/python tools/check_code_lines.py   # 0 maintained files exceed 200 lines
node --test tests/frontend_draft_workspace.test.mjs   # 4/4 通过（目录顺序、操作面板只读、评分流程入口）
node --test tests/frontend_draft_roots.test.mjs       # 加载 DraftPaperStage 时缺 gsap 依赖覆盖，既有失败
.venv/bin/python tools/project_memory.py finish --task DEV-35   # PASS
```

`frontend_draft_roots.test.mjs` 的失败发生在测试 harness 加载 `DraftPaperStage` → `WorkbenchDialog` → `gsap` 时；本次未改这两个文件，也未放宽该用例，保留失败复现。浏览器侧已按同一入口实测初稿编辑与目录定位。
