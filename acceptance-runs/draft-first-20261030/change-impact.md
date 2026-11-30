# DEV-25 变更影响记录

任务 ID / 功能 ID：DEV-25 / FEAT-DRAFT-FIRST。
实际分支、HEAD、未提交修改：main / 5dca92dbc0623998aae37f8bffeb4d013e104879；接手时已有大量未提交和未跟踪工作，全部保留，未重置或统一格式化。
本次要改变的用户行为：显式初稿模式下，前两步不要求分值；生成可编辑学生初稿，点选提问/修改，后置评分，客户确认并生成同版本套件。
本次明确不改变的行为：旧会话与冻结任务合同、多教材真实ID和partial语义、来源完整性、学生/教师隔离、UNKNOWN对账、主要版式及权限边界。

## 实际影响

- 直接模块：新增 `services/draft_first/`、初稿路由、前端初稿组件、010迁移及五类角色Skill；复用现有Agent适配器、任务表/outbox、DOCX转PDF与文件存储。
- 旧模式直接修复：`services/requirements/validation.py::apply_adjustments` 对无子题但具有公开独立分值的section不再被求和覆盖为0。
- 评分依赖：`requirements/input.py`、`validation.py`、`confirmation.py`、`integration.py` 与 `planning_actions.py` 在旧链保留总分；新链不得调用这些总分必填入口。
- 规划依赖：`exam/spec_validation.py`、`blueprint/generator.py`、`template_slots.py`、`slot_builder.py` 和 `rules.py` 仍要求整数闭合；draft_first不构造旧ExamSpec或旧slot。
- 题面/渲染依赖：`student_generation*.py`、`workbench/generated_paper.py`、`template_completion.py`、`workflow_scoring.py`、layout/native/pdf component路径均含分值或slot门禁；初稿采用独立标准渲染，不向这些入口填假分。
- 编辑/版本：复用question revisions的hash/CAS思想，不复用“修改后仍等于旧slot分值”断言；新稳定node_id及revision表是实际新增能力。
- 答题卡、通用PaperContentRevision/render_manifest与客户定稿此前不存在，不能当作已有功能接线。
- 数据迁移、模型与成本：新增隔离库迁移；生产DDL、真实计费、发布未获本轮默认授权。缓存键含来源/目录/选择/要求/prompt策略版本。

## 验证计划与执行结果

| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| P0合同检查 | 防止假分及新旧串线 | Schema/ADR/调用链审查 | IN_PROGRESS | 本文与ADR |
| D01-D06 | 无分值、独立评分及多教材来源 | 待实施后填写 | NOT_RUN | 无 |
| E01-E06 | 点选、范围、CAS、撤销和迟到结果 | 待实施后填写 | NOT_RUN | 无 |
| A01-A06 | 隔离、确认失效、套件及真实文件 | 待实施后填写 | NOT_RUN | 无 |
| R01-R05 | 排版、恢复、新旧隔离、权限和窄屏 | 待实施后填写 | NOT_RUN | 无 |
| 旧链定向回归 | 防止独立评分修复和共享路由破坏旧模式 | 待实施后填写 | NOT_RUN | 无 |

## 决策与恢复

批准变更记录：`docs/decisions/2026-10-30-draft-first-workflow.md`。
失败后的恢复步骤/不可逆影响：新表仅隔离库新增；代码保留旧分支。任何模型UNKNOWN只读取原run；不删除旧审计、旧文件或用户改动。
尚未确认的风险和下一动作：真实模型质量、完整多教材小卷、390px浏览器和逐页Word/PDF需实施后分别验证；未测不得标PASS。
