# P2 模型语义绑定：接入路线（已核对运行时）

日期：2026-11-01。范围：draft-first 接回原卷原生模板输出的最后一步——模型产出 `NativeSemanticRebindV1` bindings。本文件是"下一步聚焦轮次"的精确路线，不构成完成证据。

## 已核实的运行时入口（读了源码）

- `services/workbench/native_binding_runtime.py::NativeBindingRuntime`
  - `prepare(job, bundle)`：源规范化 `prepare_equivalent_native_source` + 保存 native-equivalent.docx。
  - `_request(job, bundle)`：构造 `RunRequest`（`role='template_semantic_rebind'`、`schema_name='native_semantic_rebind_v1'`、`capability_grant_ref='isolated-local-template-parser-no-tools'`、`max_iterations=1`、`vision_inputs`）。
  - `invoke`（继承自 `TemplateStructureRuntime`）走 Hermes/DeepSeek 适配器，模型只返回受限 JSON 提案。
- 编译：`services/workbench/native_binding_compile.py::compile_initial_binding`（jsonschema 校验 + 6 步规范化 + `compile_proposal`）→ manifest。
- 渲染：`services/workbench/native_generated.py::render_native_generated` → `render_native_public`（已用 `draft_content_to_native` 的 questions 走通确定性链）。

## 关键阻抗：draft-first 结构与原生 `question_slots_v2` 形状不同

`_request` 依赖 `question_slots_v2(structure)`、`owner_role_contract(structure, slots)`、`selector_contract(payload)`，其 `structure` 是旧 workbench 的冻结结构（含 `material_groups`、带 `id/kind/children` 的 `questions`、选项等）。draft-first 会话里的 `structure` 是参考解析结构（`sections[].questions[]`，字段不同）。因此模型绑定前还需一个**结构桥**：draft-first `structure` + `draft_content_to_native` 的 `questions` → 旧冻结结构形状。

### 实测结论（2026-11-01 复核，缩小了桥接范围）

- **结构无需桥接**：真实参考卷的 draft-first `structure`（`reference-structure.json`，9 sections、2 material_groups）直接通过 `question_slots_v2`，返回 28 slots，无报错。结构形状已与原生兼容。
- **真正的剩余缺口是 node_id ↔ 结构题号对应**：`draft_content_to_native` 用 PaperContent `node_id` 作 `local_id`；实测顶层题号一致（`q1..q19`），但子题格式不同——结构用 `q18-1/q18-2`（连字符）与复合题 `q11` 子题，而 PaperContent 用 `q11_1/q11_2/q18_1`（下划线）。模型 bindings 的 selector 用结构题号，渲染替换的 `questions.local_id` 必须与之精确一致。
- 因此桥接只需一个**确定性 id 规范化/映射**：把 `draft_content_to_native` 的 `local_id` 对齐到结构题号（或在 `draft_content_to_native` 内按结构建立 node_id→结构 id 映射），而非重构整个结构。

### 实测补充（2026-11-01）：id 对应是约定、非保证规则

- 结构全部题号：顶层 `q1..q20` + 复合题子题 `q11-1..q11-4`、`q18-1/q18-2`（共 26）。
- PaperContent 节点号：顶层 `q1..q20` + 子题 `q11_1..q11_4`、`q18_1/q18_2`（共 26）。顶层一致，子题仅 `-`↔`_` 差异。
- 但 draft-author 技能说明 `node_id` 是"平铺稳定"、题号是 `number_label`，**未承诺 node_id 与结构题号的确定性对应**；`_`↔`-` 是当前模型生成约定，不是可靠规则。
- 稳妥做法二选一：① 在 content 节点上记录 `template_slot_id`（public-question schema 已预留此字段）让 draft-author 生成时写明被替换的结构题号；② 把 node_id↔结构题号的对齐并入语义绑定步骤。两者都比硬编码 `_`→`-` 可靠，符合"不写死这份卷"。

## 剩余步骤（下一聚焦轮次）

1. 结构桥：把 draft-first `structure` 投影成 `question_slots_v2` 可消费的冻结结构（保留 `local_id`=node_id、复合题/material_group、选项、分值）。
2. 构造绑定 job：源规范化 + `parser_native_input`（段落/图片清单）+ `source_facts` + contact sheets/vision，复用 `NativeBindingRuntime.prepare/_request`。
3. 模型调用（已授权，`max_iterations=1`）：产出 `NativeSemanticRebindV1`。
4. `compile_initial_binding` → manifest；`validate_binding_proposal`（`layout_binding.py`）兜底校验。
5. `render_native_public`（questions 用 `draft_content_to_native`）→ 学生 Word/PDF。
6. 对真实参考卷逐页对照 + 处理无分值初稿与原生 schema「叶子分≥1」冲突（见 `P2-native-bridge-compat.md`）。

## 风险与边界

- 初次模型绑定通常需 `native_binding_bounded_repair`/`retry` 迭代（旧 grade-3 样例即如此），一次调用未必闭合；按现有有限修复、UNKNOWN 不自动重发边界执行。
- 不旁路 Hermes/DeepSeek Harness；模型只能返回受限 JSON，不能执行路径/脚本/改存储。
- 无分值初稿与原生渲染的分值下限冲突需在结构桥/渲染策略中显式决策，不伪造分数。
