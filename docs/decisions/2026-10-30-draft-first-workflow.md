# 先初稿后评分、点选编辑与客户定稿

状态：ACCEPTED。批准依据：2026-10-30用户明确要求按 `docs/plans/2026-10-30-draft-first-paper-editor-handoff.md` 完成新流程。本文记录实施合同，不代表功能或独立验收已经完成。

## 背景与替代规则

旧 `legacy_scored_v1` 在需求理解、规划、题面及渲染多处要求总分和逐题分值闭合，并将部分语义 REVIEW 与准入混合。新流程只在新会话显式选择的 `draft_first_v1` 中替代以下准入：未确定总分、逐题分值或评分合计差异不再阻断学生初稿；AI 的教学建议不代客户确认。

不放宽结构/schema、真实数值算术、稳定节点、版本、会话所属、权限、学生答案隔离、内容/图片完整性和文件可打开性检查。旧会话、旧 Spec、蓝图与冻结任务仍执行原规则。本决定补充 DEV-032 和主要版式策略，不删除其历史测试或把历史任务改为成功。

## 已考虑方案

1. 给旧 ExamSpec 填 0/1/均分：拒绝，会伪造评分并污染盲解、渲染及审计。
2. 全局关闭总分校验：拒绝，会破坏旧合同及正在运行任务。
3. 独立 draft_first 聚合，复用受信模型适配器、任务 outbox、文件转换和会话权限：采用。

## 数据与状态合同

- `DraftSpecV1` 冻结标题、地区、时长、用途、教材选择、来源与要求版本；`target_total_score_x100=null` 表示未定而非零分。
- `PaperContentRevision` 只含公开题面和稳定节点。节点以 `node_id/kind/parent_id/order` 表达层级，题号只是显示属性。HTML 使用 `data-node-id`，DOCX 使用同名 bookmark，manifest 绑定内容版本。
- `ScoringPlanRevision` 独立保存题目、独立评分项、小计、附加分、来源证据及未知值。小计不重复计入，bonus 单独计算；程序只计算事实，不改写 AI/客户原值。
- 任务、内容、确认和文件分别使用方案第4.3节状态。撤销创建新 revision，不回写历史。
- PostgreSQL 迁移 `010_draft_first.sql` 新增 draft spec、不可变内容/评分 revision、操作、审核、确认和 artifact manifest 表。先在隔离库验证，未授权不执行生产 DDL。

## API 与执行边界

新增独立 workbench 路由：draft-mode、draft-jobs、paper、paper-operations、edit-proposals/apply、paper-revisions/restore、scoring-proposals/apply、review-jobs、customer-confirmations、artifact-jobs 和 artifact 下载。所有写操作要求本机教师身份、会话所属、版本条件与幂等键。

生成、提问、修改、评分、审核及教师答案均经现有 DeepSeek Harness/Hermes 角色适配器，不执行模型提供的 SQL、Python、shell 或路径。ASK 只读；MODIFY 生成结构化提案，应用时由服务端重算影响、校验目标并事务 CAS。每次模型调用最多两次格式修复；UNKNOWN 只读对账，不自动重发。

首版提供明确标识的标准排版初稿。可靠原版式映射可后续复用；缺映射不声称原版式复刻，仍保持已确定纸张/分栏及完整内容。答案和评分标准只在教师私有上下文及产物中出现。

## 迁移、回退与回归

已有会话默认 legacy，只有显式 draft-mode 动作保存旧快照并创建新需求版本；不执行旧 PAUSED/UNKNOWN run。关闭新入口不影响已冻结新任务，无法兼容时暂停说明。不得把 null 转 0 后送入旧生成。

回归覆盖方案 D01-D06、E01-E06、A01-A06、R01-R05；另保留旧 requirements、规划、生成、编辑和导出测试。独立真实模型、浏览器和逐页文件证据未完成前，不宣称产品验收或 APP-E2E 通过。
