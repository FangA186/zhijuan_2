# 学生卷题号间距与分值位置（开发交接实施）

2026-11-19 · DEV-25 · 实施范围见 [开发交接方案](../../../docs/plans/2026-11-19-question-number-score-placement-handoff.md)。

## 要修到的效果

原模板首题 `1.读语段，看拼音写词语。（7分）`（分值在题干末尾），当前导出把分值放到题号后变成 `1. （6分）观察营的报名卡……`。目标为 **`1. 观察营的报名卡……。（6分）`**：句点后保留一个半角空格，分值取当前评分方案的 6 分，放回原模板对应的题干末尾。

## 实施

- **`services/draft_first/score_placement.py`（新增）**：
  - `score_position(text)`／`score_position_from_paragraphs(...)`：只识别题干（编号起始的段落）的题首／题末分值标记 `（\d+分）`，正文“得了6分”“每题2分”、章节小计、表格得分栏不参与；矛盾／缺失返回 `None`。
  - `assemble_inplace_text(...)`：在共用拼接点汇合题号、题干、评分标签，按位置把标签放到题干末行（多段题随首行）或题号后。
  - `detect_score_positions(document, blocks, sections)`：直接原位路径按题块读源段落取位置。
- **`render_student.py`**：`_inplace_ascii_numbering` 分支改用 `assemble_inplace_text`，分值和位置分开取值——分值仍来自 `score_labels`，位置来自模板。
- **`word_inplace/render.py`**（直接原位）：题块循环前调用 `detect_score_positions` 写回 `document._score_positions`。
- **`word_inplace/preview_v2/render.py`**（结构差异回退）：`compose` 里按 `slot_indices` 映射，为每题写入 `document._score_positions`。
- 标准排版／无模板调用不经过 `_inplace_ascii_numbering`，沿用原有编号与评分默认值。

## 版本

- `layout_versions.RENDERER_VERSION` → `draft-student-word-20261119.2`
- `word_inplace/compile.RENDERER` → `word-inplace-v1.20261119.2`
- `word_inplace/preview_v2.RENDERER` → `word-inplace-v2.20261119.2`

旧候选按现有 `matches`／`binding_hash` 失效，需刷新；已确认历史文件保留原样。

## 验证

- 新增 `tests/test_score_placement.py`（8 例）：检测（题末/题首/正文排除/只认编号段落）、渲染（题末、多段题首行、默认题首、无分值）、直接原位 `build_inplace_word`、结构差异回退 `preview_inplace_word` 两条路径端到端。
- 实际样卷回读：源模板首题段落判定 `score_position = end`；当前评分给首题 `（6分）`；题干首行与目标一致，导出即 `1. 观察营的报名卡上有一段自我介绍，请你根据拼音把词语写完整。（6分）`。
- 回归：相关 103 例全过（含上一份跨学科交接的拼音、选项、答题线同卷回归）。
- `tools/check_code_lines.py` 通过（0 个维护文件超 200 行）。

## 未验证 / 限制

- WPS 桌面并排视觉与 PDF 逐页目检未做（本环境无 WPS 无头、当前模型不能读图）。若题号后可见距离仍偏松，需按方案单独排查对齐／字符间距／中西文自动间距。
- 未触发付费命题／定稿／发布；教师确认与正式文件字节比对未执行。

## 代码路径

- `services/draft_first/score_placement.py`、`render_student.py`、`pinyin_text.py`
- `services/draft_first/word_inplace/render.py`、`word_inplace/compile.py`、`word_inplace/preview_v2/__init__.py`、`word_inplace/preview_v2/render.py`
- `services/draft_first/layout_versions.py`
