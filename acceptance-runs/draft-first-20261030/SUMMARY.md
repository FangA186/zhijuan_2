# DEV-25「先初稿、后评分与点选编辑、客户定稿」实施说明

日期：2026-10-30（Asia/Shanghai）。状态：实现 P0–P4 完成，真实模型小卷与隔离库已验证；真实浏览器与逐页文件视觉未验证（NOT_RUN）。

## 一、完成了什么

### 1. 独立新模式（不污染旧模式）
- 新增 `draft_first_v1` 聚合，旧会话/冻结任务保持 `legacy_scored_v1`；显式升级保存旧快照，不执行旧 PAUSED/UNKNOWN run，未重发或改动 95d6 会话。
- 不向旧 `ExamSpec`/`BlueprintGenerator` 填假分；`target_total_score_x100=null` 表示“未定”而非零分。

### 2. 修复独立评分旧缺陷（BUG-20261030-005）
- `apply_adjustments` 不再把 `questions=[]` 的独立评分 section 求和成 0。
- 按“空题目 + 正整数分 + 整卷闭合”识别为 `scoring_only` 非生成实体，不按标题特例、不虚构题目；歧义空 section 仍失败。

### 3. 数据与合同
- 新增 7 份 Schema（DraftSpec / PaperContent / ScoringPlan / draft-generation / paper-operation / paper-review / teacher-answers）。
- `database/010_draft_first.sql`：不可变内容/评分 revision、操作、审核、确认、产物表及 append-only 触发器。

### 4. 后端能力（services/draft_first/）
- 初稿生成、元素点选提问（ASK，零写入）、修改提案（MODIFY，CAS+范围+依赖失效）、后置评分、AI 审核、客户确认、文件套件与下载路由。
- 五个 Agent 角色（draft-author / paper-editor / scoring-planner / paper-reviewer / answer-author）接入 DSH/Hermes 与 strict schema。
- DOCX/PDF 渲染：学生卷、答题卡、教师答案；初稿标“初稿/待客户确认/未完整”，不印假分；教师答案不进学生投影。

### 5. 前端能力
- 四阶段标签、无总分/评分阻断的基本信息页、语义节点预览与点选、提问/差异/应用/撤销、评分方案、客户定稿与下载。

## 二、如何验证

| 验证项 | 结果 |
| --- | --- |
| 离线 unittest | 32 项通过 |
| 隔离 PostgreSQL 集成（010 迁移 + 生成/应用/撤销/确认/产物失效 + GET /paper） | 3 项通过（一次性容器，已删除） |
| 前端组件测试 | 5 项通过 |
| 前端构建（tsc + vite） | 通过 |
| 200 行门禁 / project_memory check | 通过 |
| 真实模型小卷（用户授权计费） | draft_author 5 题 EDITABLE_DRAFT 无分值；scoring_planner 首轮+细化后闭合 100（独立书写 2 分保留，maximum_x100=10000，unknown=[]） |

## 三、待验证 / 未完成

1. **真实浏览器**：桌面与 390px 实际点按、按钮禁用原因、网络响应、刷新恢复、控制台——本会话无浏览器 DOM/截图工具，未验证。
2. **逐页 Word/PDF 视觉核对**：仅离线合成样本转换，未做真实业务卷逐页检查。
3. **生产 DDL / 发布**：数据库迁移只在一次性隔离容器验证，未在生产执行。
4. **95d6 旧 PAUSED 任务**：未重发、未改动（按方案要求保持）。
5. **BUG-20261030-005 的 Notion 同步**：本会话无 Notion MCP，待补。
6. **少量遗留工程项**：DraftSpec 的 `curriculum_selection/content_outline` 宽对象需在真实目录下收紧；`render_manifest` 的 PDF 页面区域映射仍为 null（POC 未做 DOCX→PDF 定位）。

## 四、交付物

- `acceptance-runs/draft-first-20261030/report.md`（完整报告）
- `acceptance-runs/draft-first-20261030/change-impact.md`、`test-plan.md`
- `acceptance-runs/draft-first-20261030/live-evidence.json`、`live-paper.json`、`live-plan.json`、`live-closure.json`（真实模型证据，脱敏）
- `progress/handoffs/DEV-25--draft-first-p0p4-implementation-20261030.yaml`（交接）
- `progress/bugs/BUG-20261030-005.yaml`（独立评分缺陷记录）
