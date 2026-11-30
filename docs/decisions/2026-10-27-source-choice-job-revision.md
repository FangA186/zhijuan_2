# 源证据单选升版与任务归档迁移

日期：2026-10-27。关联任务：DEV-21（BUG-20261027-002）。依据：用户要求云南九年级道法卷把原卷已明确“只有一项符合题目要求”的 24 题从 `multiple_choice` 纠正为 `single_choice`，并同时修正第 28 题计划 brief 与原卷任务卡语义不一致；允许必要模型调用，但不得整卷重解析、不得伪造证据。

## 问题

原卷选择题题干已明确单选，解析结果却标成多选；计划 `slot_028` 的 brief 描述的是另一套任务，与模板卡片三段任务不符。两项都必须在同一版本里生效，否则已生成题目、文件和确认记录会指向不同语义。

`generation_jobs` 以 `exam_id` 为主键（一 exam 一任务）。既有 `JobRepositoryReadMixin.create` 已在“上一任务终态且 revision/spec_revision 变化”时把旧快照写入 `generation_job_history` 再覆盖；迁移应复用该归档路径，而不是另造并行 job 表或改写已完成任务。

## 决策

1. 单选纠正只允许“原标题明确要求单选”的分区叶题，且仅改 `kind`；结构版本 +1，其他题号、分值、材料、答题空间和排序保持不变。`pdf_component_rebase.rebase_structure` 逐项核对：结构问题集合一致、仅 proof 列出的叶题 multiple→single、其余字段完全一致、`question_slots_v2` 目标映射不变，随后重算 `structure_digest` 与绑定 `digest` 并记录 `structure_revision_proof`。任何超范围差异直接拒绝。
2. 绑定不重新编译。PDF 组件编译依赖当时的候选 payload、几何校正与家具复核，未持久化到可重放形态；重算会制造新证据。只允许在 source-proven kind 变更下重绑结构身份。
3. 计划升版：`source_choice_revision.corrected_plan` 冻结除 `kind`/`source_kind` 外的全部教育决策；第 28 题 `design_brief`/`objective` 由教师侧显式给出并限定在材料组槽位，重算 `plan_hash`。
4. 任务升版走 `generation_jobs` 归档：旧任务终态时写入 `generation_job_history`，新任务使用新 `job_id`、`revision+1`、`spec_snapshot.confirmed_template` +1，`reference_layout_snapshot` 使用重冻结结果；随后通过 outbox 派发。旧结果、旧文件、旧费用记录保留为历史，生成文件在新任务完成前标记 STALE。

## 验证与边界

- `acceptance-runs/dev21-revision-20261027/prepare_yunnan_revision_job.py` 只读产出：结构 v2→v3、24 个 single_choice、模板 v4→v5、计划 revision 1→2、绑定与冻结版式摘要，`mutations=0`。
- `tests/test_pdf_component_rebase.py` 覆盖仅改 kind、越界改分/加题/改版本、proof 缺失或重复、旧绑定摘要失效等拒绝路径。
- 尚未实现：原子“归档→升版→重冻结→存计划→派发”admission 与 UI 入口；执行会产生 28 次计费调用，需单独授权。下一会话应在 `generation_exam_state.blueprint` 与新计划对齐、workbench 会话 CAS 和 `JobRepositoryReadMixin.create` 归档校验上补齐，并用 fake 事务测试后再实跑。
- 本次不改变公开投影、不新增 Agent 框架、不做数据库迁移；旧绑定证明被改写时仍按原门禁拒绝。

## 执行期补充（2026-10-27）

实际派发暴露两处身份约束，已写入实现并各留回归：

1. **计划模板快照不能替换成确认记录。** 作者阶段 `frozen_template_context` 要求快照带 `source_kind='upload'`、`curriculum`、`purpose`、`template_match`、`template_policy`；把 `confirmed_template`（仅 template_id/版本/确认号）当作快照会让 28 个槽位在调用前全部 `REFERENCE_UPLOAD_REQUIRED`。因此只替换快照里的 `structure`，`confirmed_template` 保持与 `exam_template_confirmations` 一致，渲染阶段的 `TemplateService.get_current_selection` 比对才不会阻塞。
2. **模板结构必须用 `safe_template_structure` 形状。** `project_structure` 产出 `slots[].slot_id + question_type`，而作者校验读取 `template_slot_id + kind`；直接使用会让 `validate_generation_slot` 抛 `KeyError`。升版先生成 `project_structure`，再经 `safe_template_structure` 归一化。
3. 派发前对新 job 逐槽执行 `validate_generation_slot(frozen_template_context(...))`，把上述两类错误挡在写库/计费之前。

两次失败尝试均在调用模型前结束（`REFERENCE_UPLOAD_REQUIRED` 与 `KeyError`），已用 `acceptance-runs/dev21-revision-20261027/backup/pre-revision-rows.json` 精确回滚：会话 v33、旧任务 COMPLETED、文件 READY、旧任务历史行清除；无计费调用产生。

## 实际执行结果（2026-10-27 晚）

用户授权计费后执行了升版。前两次尝试都在调用模型前失败（模板快照形状、`template_slot_id` 结构），已用备份精确回滚且 0 计费；第三次 28 槽真实生成成功：24 个 `single_choice`、第 28 题三段任务、28/28 REVIEW，31 次作者调用共 565,951 tokens。

机械渲染仍未通过（14 项）。根因不是题型升版，而是材料组公开块与冻结组件路径/角色不一致（第 25 题三张卡、第 27/28 题题头），以及容量校验按字符数而非显示宽度：CJK 文本在相同 `max_characters` 下更宽，超出源框。因此未登记 READY 文件、旧文件保持 STALE，候选 PDF/DOCX 仅作未验证证据。

结论：升版链路（归档、结构重绑、计划冻结、槽位补齐、失败槽重试）已可执行；剩余工作是材料组逐组件生成与宽度感知容量，再做一次纯本地重渲染。不得把候选文件当成验收通过。
