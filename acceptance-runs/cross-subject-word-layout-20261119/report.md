# 跨学科学生卷排版：选择题、作答横线与拼音（开发交接实施）

2026-11-19 · DEV-25 · 实施范围见 [开发交接方案](../../../docs/plans/2026-11-19-cross-subject-word-layout-handoff.md)。

## 实施内容

三类排版问题在学生卷共用 Word 渲染路径修复，覆盖直接原位、结构差异回退与标准排版三条入口。

### 1. 选择题：溢出整组改单列，不再试两列

- `services/draft_first/adaptive_options.py`：新增共享测宽 `measure_advance`／`option_advance`／`fit_columns`。横向整组只有在每个选项都能在其单元一行放下时才保留原列数；任一溢出、显式换行或公式（LaTeX 标记／运算符字形）→ 整组单列。`adaptive_columns` 只返回“最宽可用列数或 1”，删除原来的 `(4,2,1)` 逐档降列。
- `services/draft_first/choice_layout.py`：所有入口（`columns=None`／`columns='adaptive'`／固定列数）统一走 `fit_columns`；带子配图的选项组返回 `False`，交回调用方逐项竖排以保留图片；单列表格用 `fit_public_table` 铺满正文宽，续行自然折行。

### 2. 作答横线：标签后起线、续行从左起、满宽到右界

- `services/draft_first/blank_space_contract.py`：新增 `long_answer_rows(node)` 分类。识别“标签＋换行＋重复横线”“标签＋横线同行”“纯横线行”；`作答区/答题区/作答区域` 仍走原空白路径；句中短空（如 `请画出函数图象：____`，下划线 < 12）与混合正文保持原文字、不重排。
- `services/draft_first/answer_lines.py`：新增 `render_long_answer`，用 Word 原生下划线前导符右制表位画满宽线，标签后直接起线，续行从左界起线，保留行数与首个书签。不再把下划线当字面字符输出。
- 接线：`render_student._render_node`、`word_inplace/preview_v2/blocks.answer_elements`、`template_answer_space.render_response_rules` 均先走 `render_long_answer`。

### 3. 拼音与混排：声调音节使用西文字体

- `services/draft_first/pinyin_text.py`：`has_pinyin`（仅声调元音判定，不把英语／单位／化学式当作拼音）与 `LATIN_FACE`。
- `source_typography.set_run_style`、`word_inplace/preview_v2/styles._apply`、`word_inplace/render.set_paragraph_text`：含拼音的运行把 `w:ascii`／`w:hAnsi` 设为 Times New Roman，`w:eastAsia` 保留原中文字体，避免 WPS 对 宋体拉丁做字距拉伸与音节内断行。

### 4. 版本与候选身份

- `layout_versions.RENDERER_VERSION` → `draft-student-word-20261119.1`
- `word_inplace/compile.RENDERER` → `word-inplace-v1.20261119.1`
- `word_inplace/preview_v2.RENDERER` → `word-inplace-v2.20261119.1`

旧候选按现有 `matches`/`binding_hash` 机制失效，需刷新预览；已确认的历史文件保持原样。

## 验证

- 单元测试：新增 `tests/test_layout_adaptive_options.py`（5 例）、`tests/test_draft_answer_lines.py`（9 例）、`tests/test_draft_pinyin.py`（4 例）；更新 `tests/test_word_preview_v2_roles.py` 与 `tests/test_word_preview_v2.py` 断言到新版本。
- 回归：`python -m unittest` 相关 94 例全部通过（选项、作答、拼音、word_inplace、word_preview_v2、native 选项／作答）。
- 渲染：合成卷 `verify_layout.docx`（含拼音选项、四长选项、带标签长答）本地 LibreOffice 转 PDF 成功；DOCX XML 回读确认长选项为 1 列×4 行、下划线前导符右制表位位于正文右界（pos 9866 twips，`w:val=right`、`w:leader=underscore`）。
- `tools/check_code_lines.py` 通过（0 个维护文件超 200 行）；`project_memory.py check` 通过（structure）。

## 未验证 / 限制

- **WPS 桌面视觉未做**：本环境无可用的 WPS 无头转换，且当前模型不能读图，未做“拼音字距、音节断行、线端、可写高度”的逐页视觉对照。方案中“单独改变字体／断词／对齐方式”的对照实验留待可读图或 WPS 环境补做。
- **拼音未做按音节拆 run**：当前为“含声调拼音的运行整体给西文字体”，已解决 宋体拉丁字距与音节内断行的主因；未按方案把每个音节拆为独立 run 以显式控制断行边界。
- 预存在且与本改动无关的失败：`tests/test_blank_space_integrity.py::test_text_and_rules_not_blank`（5 个下划线被 `[_＿─—-]{3,}` 判为规则行，不触发“占用”）。未放宽安全规则，仅记录。
- 未触发付费命题／模型调用、定稿或发布。

## 代码路径

- `services/draft_first/adaptive_options.py`、`choice_layout.py`、`answer_lines.py`、`pinyin_text.py`、`blank_space_contract.py`、`source_typography.py`、`render_student.py`、`layout_versions.py`、`template_answer_space.py`
- `services/draft_first/word_inplace/render.py`、`word_inplace/compile.py`、`word_inplace/preview_v2/__init__.py`、`word_inplace/preview_v2/styles.py`、`word_inplace/preview_v2/blocks.py`
