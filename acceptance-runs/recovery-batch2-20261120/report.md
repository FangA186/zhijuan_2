# 批次 2：排版节点接管与四维校验（根治丢节点与倒序）验收报告

依据 [知卷全流程容错、分级兜底与不锁死恢复方案](../../docs/plans/2026-11-19-paper-generation-recovery.md) 实施批次 2。本报告仅记录本轮实际编辑、运行并直接观测到的结果。

## 一、实现范围

1. **OOXML 四维完整性校验与可读节点定位**
   - 新增 [word_integrity.py](../../services/draft_first/word_integrity.py)（165 行）：
     - 提供 `node_label`（如 `第8题第（1）小题的作答区(sq1_as)`）、`preorder_node_ids` 与 `assert_ooxml_tree_integrity(root, content, grid_bound)`。
     - 校验四大维度：书签完整性与唯一性（无漏/无重/无未知书签）、父子归属封闭性（子女必须在父后且不得跨入下一个兄弟区间，兼容 `grid_bound` 作文格与 `composite_render` 共享段落型组合题）、阅读顺序单调性（严格按树 `(order, node_id)` 前序，兼容完形填空同行作答格），并与 [word_quality.py](../../services/draft_first/word_quality.py)（34 行）既有的容量留白、几何签名及图片数量校验整合。

2. **单段多书签防覆盖与覆盖率报错可读化**
   - 更新 [template_bookmarks.py](../../services/draft_first/template_bookmarks.py)（75 行）：将 `MARKER` 改为按文档/标记顺序追加的空格分隔有序列表，`restore_public_bookmarks` 按序依次插入 `w:bookmarkStart` 并配对 `w:bookmarkEnd`，彻底解决组合题单段多书签互相覆盖导致丢失的问题；未知/重复/缺失时输出具体中文节点标签。
   - 更新 [node_bookmarks.py](../../services/draft_first/node_bookmarks.py)（41 行）：`assert_node_coverage` 使用 `node_label` 输出缺失、重复、未知节点定位。

3. **显式节点接管注册表与混合子节点按序排版**
   - 新增 [render_claims.py](../../services/draft_first/render_claims.py)（53 行）：`RenderClaims` 与 `attach_claims` / `claim_node` / `is_claimed` / `assert_claims_complete`，在整份 Word 排版期间强制登记每个公开节点的接管组件，防止静默丢节点或重复渲染。
   - 更新 [choice_layout.py](../../services/draft_first/choice_layout.py)（116 行）：新增 `render_option_group` 与 `render_question_children`，按精确兄弟顺序遍历题目/小题子节点，仅把连续叶级 `option` 段成组排版为选项表，紧邻前后的 `paragraph`、`answer_space`、`image`、`subquestion` 均保留原位渲染。
   - 更新 [letter_layout.py](../../services/draft_first/letter_layout.py)（50 行）：拆出 `is_letter_question` 并在 `render_letter` 透传 `answer_space_renderer` 与记录节点接管。
   - 更新 [composite_render.py](../../services/draft_first/composite_render.py)（97 行）：为共享材料、题目、选项与作答区登记 `RenderClaims`，并在预检中阻止含子节点的复合子节点被跳过。
   - 更新 [render_student.py](../../services/draft_first/render_student.py)（186 行）：改用 `render_question_children` 并在 `student_docx` 非扫描路径收尾强制执行 `assert_claims_complete(document)`。

4. **根治 `preview_v2` 丢孙级作答区、倒序与 `blank_rows` 行距缺陷**
   - 更新 [plan.py](../../services/draft_first/word_inplace/preview_v2/plan.py)（57 行）：移除 `strip_answers`，改为树前序 `top_sections` / `slot_indices` 与 `make_answer_renderer(bound, slot_style, pre_styled)` 原位作答区回调。
   - 更新 [render.py](../../services/draft_first/word_inplace/preview_v2/render.py)（194 行）：不再先全局剥离作答区再追加到题末，而是在 `_render_node` 原位输出各级/孙级作答区与混合子节点；将 `pre_styled`（`blocks.answer_elements` 与 `render_long_answer` 创建的段落）从 `apply_preview_styles` 排除，避免覆盖 `Pt(22)` 行距与下划线制表符；用 `is_letter_question` 保护信件题多行切分，并在 `mark_generated` 前校验 `claims.assert_complete()`。
   - 更新 [blocks.py](../../services/draft_first/word_inplace/preview_v2/blocks.py)（190 行）与 [writing_grid.py](../../services/draft_first/word_inplace/preview_v2/writing_grid.py)（91 行）：修复 `blank_rows` 原先将 `line_spacing` 错设为 `18`（18 倍行距）而非 `Pt(18)` 的缺陷，为 `rule`/`blank` 作答行补充 `_ensure_min_spacing`；固定共享材料书签落在 `<w:p>` 并登记 `RenderClaims`。
   - 更新 [word_inplace/render.py](../../services/draft_first/word_inplace/render.py)（187 行）：移除已冗余的 `_ensure_children` 补丁，改为全程 `RenderClaims` 接管闭环校验。

5. **刷新渲染器安全版本**
   - 更新 [compile.py](../../services/draft_first/word_inplace/compile.py)（`word-inplace-v1.20261120.1`）、[__init__.py](../../services/draft_first/word_inplace/preview_v2/__init__.py)（`word-inplace-v2.20261120.1`）与 [layout_versions.py](../../services/draft_first/layout_versions.py)（`draft-student-word-20261120.1`），同步调整 [test_word_preview_v2.py](../../tests/test_word_preview_v2.py)（108 行）版本比对。

## 二、离线回归测试与代码门禁（全部在末次编辑后运行并观察通过）

- **批次 2 新增回归与故障注入测试**（[test_batch2_word_claims_integrity.py](../../tests/test_batch2_word_claims_integrity.py)，196 行，5 项全通过）：
  - 73 节点嵌套试卷（`section` → `shared_material` / `question` → `subquestion` → 孙级 `answer_space` + 选择题选项）在 `preview_inplace_word` 下 100% 保留全部书签且与 `preorder_node_ids` 完全一致；
  - 混合兄弟节点（`paragraph + option×4 + answer_space`、`answer_space + paragraph + subquestion + answer_space`）保留水平选项表、精确兄弟顺序及孙级带标签长作答行 `w:leader="underscore"` 制表符；
  - 单段 5 书签经 `mark_generated` + `restore_public_bookmarks` 保持精确顺序，`完形填空` + `语法填空` 组合题端到端通过四维校验；
  - XML 故障注入（缺失孙级作答区、重复书签、兄弟倒序、跨小题越界）均抛出带中文节点标签（如 `第8题第（1）小题的作答区(sq1_as)`）的 `ValueError`；
  - `RenderClaims` 漏接管与重复接管均抛出带中文定位的 `ValueError`。
- **Word 与排版全套回归（78 通过 / 0 失败 / 耗时 1.880s）**：
  - `.venv/bin/python -m unittest tests.test_batch2_word_claims_integrity tests.test_word_preview_v2 tests.test_word_preview_v2_roles tests.test_word_preview_v2_styles tests.test_word_inplace tests.test_word_inplace_subquestions tests.test_word_inplace_safety tests.test_word_cache_version tests.test_scored_multiline_integrity tests.test_layout_adaptive_options tests.test_draft_template_choice_columns tests.test_pdf_composite_repair tests.test_final_document_format tests.test_layout_word_only tests.test_layout_adoption_guard tests.test_pdf_major_layout tests.test_draft_template_bookmarks` → `Ran 78 tests in 1.880s — OK`
- **模板渲染与质量附加回归（17 通过 / 0 失败 / 耗时 13.258s）**：
  - `.venv/bin/python -m unittest tests.test_draft_template_quality tests.test_draft_template_render tests.test_draft_template_response_rules tests.test_draft_template_grid tests.test_template_mixed_projection` → `Ran 17 tests in 13.258s — OK`
- **批次 1 回归（11 通过 / 0 失败 / 耗时 0.76s）**：
  - `.venv/bin/python -m pytest -q tests/test_batch1_material_fallback.py tests/test_batch1_word_pdf_decoupling.py tests/test_batch1_reconciling_unlock.py` → `11 passed in 0.76s`
- **既有基线对照（`tests.test_blank_space_integrity`）**：
  - `.venv/bin/python -m unittest tests.test_blank_space_integrity` → 5 项通过、仅既有历史失败项 `test_text_and_rules_not_blank`（与批次 2 改动前观测一致，未引入新失败）。
- **代码行数与项目账本门禁**：
  - `.venv/bin/python tools/check_code_lines.py` → `0 maintained files exceed 200 lines`
  - `.venv/bin/python tools/project_memory.py check` → `PASS`（`record_structure_only`）

## 三、本机服务重载与范围说明

- 重载前检查本机容器 `zhijuan-workflow-20260922-pg` 数据库 `zhijuan_local`：`generation_jobs` 中 `QUEUED` 与 `RUNNING` 均为 `0`，`generation_job_outbox` 未派发记录为 `0`。
- 执行 `launchctl kickstart -k` 重载 `com.zhijuan.local.api`（PID `14640`）与 `com.zhijuan.local.worker`（PID `14670`），随后请求 `GET http://127.0.0.1:8000/readyz` 返回 HTTP `200` 与 `{"status": "READY", ...}`（全部 7 项组件 `ok: true`）。
- **前端 / 浏览器验证说明**：批次 2 为纯后端 Word 排版节点接管、书签恢复与 OOXML 四维校验改造，未修改 `apps/web/` 下任何前端文件与交互界面，故本批次未单独执行前端构建与桌面浏览器 UI 重测。
- **未修改范围说明**：按计划本次仅涉及核心 Word 排版与校验改造（未触发任何计费 AI 调用，未改动用户既有历史会话，未同步 Notion 或提交 Git）。
