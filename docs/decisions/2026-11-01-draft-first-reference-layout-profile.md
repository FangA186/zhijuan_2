# ADR：初稿流程的参考版式轮廓（DraftLayoutProfile）与未知保持

状态：PROPOSED
提出人/日期：实现 agent / 2026-11-01
批准人/日期：尚未批准（待原对话 Codex 独立验收与用户版式终审）
关联任务/功能：FEAT-REFERENCE-LAYOUT、FEAT-DRAFT-FIRST（延续 DEV-25）

## 背景和约束

初稿优先流程在 `services/draft_first/input.py::prepare_draft_input` 里把 `structure.layout` 的空 `paper_size/columns` 静默写成 `standard_draft_v1` + A4 + 单栏，导致上传的横向双栏参考卷版面在最终学生 Word 中丢失。约束：不重命题、不改评分/内容/确认语义；PDF/图片原件不能假装拥有原生 Word 模板；未知信息不得当默认值。

## 可选方案与证据

1. 只改两个默认值（A4→A3、1→2 栏）：拒绝，仍写死且不反映真实横向自定义纸张与表格模拟双栏。
2. 让 AI "更认真排版"：拒绝，不可审计、无法证明使用了哪一版模板。
3. 新增版本化 `DraftLayoutProfile`，程序确定性读取 OOXML（纸张宽高/方向/页边距/原生分栏/表格网格/文本框/字体），空几何保持 `null` + `unknown_fields`，与"采用哪种渲染"分离：采用。

证据：真实参考卷 `高新一小五年级语文试卷(1).doc` 隔离转换后实测为横向 375.06×260.0mm、原生 2 栏、16 表（11 列信息栏 + 14 张 2 列答题框 + 20×48 合并评分表）、4 文本框；宋体/SimSun/楷体已映射，`Arial Unicode MS` 标 needs_substitution。原 `.doc` hash 与既有验收 `source.json` 一致。

## 选择及原因

- `DraftLayoutProfile` 契约：`contracts/draft-layout-v1.schema.json`，`layout_hash` 由规范 JSON 摘要自证；只承载可程序核对的几何/结构/字体事实，不含整份 OOXML 或 AI 绑定大块。
- 原生 `w:cols`（`native_columns`）与表格模拟双栏（`tables[]`，含 grid/合并/嵌套）、文本框（`textboxes_count`）分开表示，不压成一个列数。
- 冻结侧 `layout_preferences` 增加 `layout_status`（READY/PARTIAL/NOT_DETERMINED/STANDARD_SELECTED）与 `reference_notes`；`paper_size/columns` 仍作为"采用值"保留但不再被当作"已识别事实"，空几何不标 READY。
- 渲染侧 `new_document` 优先按 `layout_profile.sections[0]` 应用真实页设置；无 profile 时保留原标准行为，向后兼容仅含 `paper_size/columns` 的旧 spec。

## 数据、接口、权限、成本与兼容影响

- 无数据库迁移；profile 随既有 `spec` jsonb 冻结，仅追加可选字段，向前兼容旧 spec。
- `_reference_docx` 只读模板源包与文件存储，不改变权限或调用模型，无新增计费。
- 本 ADR 不覆盖 AI 语义绑定（题组/评分字段/作答区到 PaperContent 的映射，P2）与原生包复用卫生（P2/P5）；绑定版本与产物失效规则仍待后续 ADR。

## 实施/迁移/回滚

- 回滚：删除 `layout_preferences` 新增字段或停用 `_apply_layout_profile` 即可回到旧标准渲染；无不可逆影响。
- 迁移：无需；旧会话 spec 不受影响，新参考版式由后续 P2 绑定与重新确认启用。

## 必须重跑的测试

- `tests/test_draft_layout_profile.py`（新版式抽取/冻结/渲染接线）。
- `tests/test_draft_render.py` + `tests/test_draft_*.py`（标准渲染与评分/确认回归）。
- `tests/test_reference_layout_extract.py`（复用 `extract_reference_layout` 未破坏）。
- `tools/check_code_lines.py`（单文件 200 行门禁）。

## 关联文件及被替代决定

- 扩展 `docs/decisions/2026-10-29-major-layout-fidelity.md`、`docs/decisions/2026-10-30-draft-first-workflow.md`（其第 31 行开放项）。
- 关联实现：`services/draft_first/layout_profile.py`、`services/draft_first/input.py`、`services/draft_first/docx_helpers.py`、`contracts/draft-layout-v1.schema.json`。
- 待后续：P2 语义绑定与"参考版式链路完成"的独立验收记录。