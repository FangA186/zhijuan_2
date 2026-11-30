# 六份试卷验收结论与兜底清单（2026-10-28）

范围：`shijuan/` 下 6 份原件，走“上传 → 结构解析 → 要求确认 → 规划 → 生成 → 渲染/登记”全流程。
证据目录：`acceptance-runs/dev21-six-paper-live-20261027/`。

## 1. 逐份结论

| 试卷 | 结论 | 依据/阻塞 |
|---|---|---|
| 长郡语文（解析版） | **已登记学生卷**：21 页 PDF/DOCX，READY | 全文无命题者/答案用语；标题为原卷标题；题量覆盖校验通过；版式经教师授权“重新分页”，`layout_review_required=true`；材料中仍有少量说明句待人工复核（BUG-009） |
| 云南道法 | 模板确认与规划**已通过**，停在版式锁定 | 缺逐题分值已按“大题合计均分（余数给最后一题）”推定并标注待复核；题型 `composite/constructed_response` 已映射为 `short_answer`；版式 15 页仍有 **367 个未分类元素**，需在版式核对页确认（BUG-013） |
| 湖南英语 | **未生成** | 所选教材在词表目录中没有已登记词表图片；需教师选择或上传词表页 |
| 三年级英语 | **STRUCTURE_ONLY** | `NATIVE_SOURCE_OBJECT_UNSUPPORTED`（旧式嵌入对象/图片能力） |
| 三数（上） | **STRUCTURE_ONLY** | 同上 |
| 高新一小 | **BLOCKED** | `NATIVE_SOURCE_OBJECT_UNSUPPORTED`，版式/绑定无法锁定 |

> 只有长郡存在真实 READY 文件；此前“云南 8 页”只是本地渲染实验，未登记，已在报告中更正。

## 2. 本轮新增/修好的兜底（不是局部补丁）

| 能力 | 行为 | 记录 |
|---|---|---|
| 旧格式上传 | 按内容嗅探 `.doc/.rtf/.docx/PDF`，隔离 LibreOffice 转换；假 DOCX/内容不匹配明确拒绝 | BUG-20261027-012…017 |
| 解析版提醒 | 文件名含“解析/答案/教师版/详解”时明确提示“学生卷可能混入解析文字” | BUG-20261028-009 |
| 命题者用语 | `STUDENT_META_TEXT` 命中即 FAIL，进入修复重试；生成侧禁止出题用语 | BUG-20261028-006 |
| 漏题 | 任一叶子节点题干/选项/表格在 DOCX 中找不到 → `QUESTION_RENDER_INCOMPLETE`，不静默少题 | BUG-20261028-011 |
| 版式兜底 | 教师显式授权后沿用原模板重新分页；文件标 `layout_review_required=true`、摘要写明需复核 | 决策 + `layout_fallback` 授权 |
| 上游 502 | 受理阶段无 run_id 的作者失败允许“仅重试失败题”，保留已完成题 | BUG-20261028-010 |
| 缺逐题分值/非标准题型 | 按大题合计等分推定（余数给最后一题）并在 guidance 标注；`composite/constructed_response` 映射为 `short_answer`，未知题型仍拒绝 | BUG-20261028-012 |
| 页眉方框 | 小尺寸装订线不再塞入文字，方框消失 | BUG-20261028-007 |
| 标题 | 缺 title 时取原卷卷头标题，不再退成“原创试卷” | BUG-20261028-008 |

## 3. 仍 OPEN 的问题

- `BUG-20261028-005`：长郡原版式仍有 2 处容量差（`mg_reading_i`、`q17_3`）；当前用授权重排交付，原版式保真未达成。
- `BUG-20261028-009`：解析版中的说明/评点段可能被当作学生材料；需教师按页复核，或后续做“原文 vs 解析”分类。
- `BUG-20261028-013`：参考版式锁定需要逐题绑定，后台没有自动绑定路径；云南规划完成后停在这里。
- `structure_local_closeout` 的 2 项测试：`http_runner.py` 已修改，指纹校验按设计拒绝旧事件；需在提交该文件时更新取证基线。

## 4. 需要教师输入才能继续

1. 云南：版式逐题绑定（或允许后台按题号自动绑定后锁定）；分值已推定为 9 题均分并在界面提示复核。
2. 湖南英语词表页（教材目录无登记图，可上传本地词表图片）。
3. 长郡材料中的说明句是否保留：逐页复核；若需删除，需明确“原文 vs 解析”的界限。

## 5. 2026-10-28 新增

- 生成中实时 Word 预览：真实 DOCX 在页面渲染，面板可折叠；验收见
  `acceptance-runs/dev21-live-word-preview-20261028/README.md`（增量刷新待真实生成复测）。
- 英语词表页上传/选择已关闭：上传接口 410，英语规格不再构建 `english_constraints`，
  工作台提示“词表页功能已关闭”，见 `docs/decisions/2026-10-28-english-vocabulary-pages-disabled.md`。

## 6. 可复现检查

```bash
.venv/bin/python acceptance-runs/dev21-six-paper-live-20261027/verify_paper.py <session_id>
.venv/bin/python -m pytest tests/test_student_meta_text.py tests/test_native_question_coverage.py \
  tests/test_render_failure_summary.py tests/test_legacy_document_admission.py -q
.venv/bin/python tools/check_code_lines.py
.venv/bin/python tools/bug_memory.py check
```
