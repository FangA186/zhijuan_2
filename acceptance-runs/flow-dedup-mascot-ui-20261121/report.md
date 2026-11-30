# 系统性排版流修复、题号去重与可拖拽动画人物「AI 调版式」验收报告（2026-11-21）

## 1. 改动摘要

### 后端系统性修复
- **样式继承与分页流职责分离**（[styles.py](../../services/draft_first/word_inplace/preview_v2/styles.py)）：从原模板样本段落复制 `pPr` 时剥离 `keepNext` / `pageBreakBefore`，只继承外观（字体、字号、缩进、对齐、行距、段距），不再让原模板偶然残留的分页属性传染新题和选项尾行。
- **单列选项改普通段落渲染**（[choice_layout.py](../../services/draft_first/choice_layout.py)）：当 `columns <= 1` 时直接交由普通段落渲染，消除带灰框的 4×1 表格与多余行高；多列选项表统一仅前 `N-1` 行设 `keep_with_next=True`，尾行恒为 `False`。
- **题号前缀去重**（[score_placement.py](../../services/draft_first/score_placement.py)、[render_student.py](../../services/draft_first/render_student.py)、[PaperNodeView.tsx](../../apps/web/src/pages/conversation/PaperNodeView.tsx)）：补齐 `question` / `subquestion` 的重复编号剥离逻辑，Word 导出与前端画布均不再出现 `1. 1.` / `第1题 1.`。

### 前端界面调整
- **删除 `.wb-editor-heading` 与「试卷编辑」按钮**（[DraftPaperStage.tsx](../../apps/web/src/pages/conversation/DraftPaperStage.tsx)、[DraftWorkspaceTools.tsx](../../apps/web/src/pages/conversation/DraftWorkspaceTools.tsx)）。
- **工具栏直出预览入口**（[DraftWorkspaceTools.tsx](../../apps/web/src/pages/conversation/DraftWorkspaceTools.tsx)）：将原「打印预览」弹窗内的「Word 预览」、「PDF 预览」及排版复核状态直接提取至 `class="draft-toolbar"`。
- **可自由拖拽动画人物浮标「AI 调版式」**（[LayoutMascotSvg.tsx](../../apps/web/src/pages/conversation/LayoutMascotSvg.tsx)、[LayoutMascotCopilot.tsx](../../apps/web/src/pages/conversation/LayoutMascotCopilot.tsx)、[layoutMascot.css](../../apps/web/src/pages/conversation/layoutMascot.css)）：支持全屏自由拖拽（松手即停留并持久化位置至 `localStorage`，拖拽不误触弹窗），点击弹出紧贴浮标且自动防裁切的「AI 调版式」小对话框。

## 2. 验证结果（最终修改后实测）

| 检查项 | 结果 |
| --- | --- |
| `tools/check_code_lines.py`（200 行单文件限制） | **PASS**（`0 maintained files exceed 200 lines`） |
| 后端核心回归套件（`test_word_layout_agent_mcp` + `test_word_layout_override_and_loop` + `test_doc_partial_inplace_and_dsh_vision` + `test_batch2_word_claims_integrity`） | **PASS**（17/17） |
| `test_word_preview_v2*.py` | **PASS**（13/13） |
| 前端 `cd apps/web && npm run build` | **PASS**（2.13s，0 报错） |
| Word 视觉渲染核对（会话 `5b433553-1696-5d64-bd1d-95ce6d16d89d` v2） | **PASS**（无 `1. 1.`，无 4×1 灰框表，左栏自然排满，0 留白告警） |
| 桌面端浏览器实测（1280×800，教师角色，只读不触发计费） | **PASS**：`.wb-editor-heading` 数量 `0`，「试卷编辑」按钮数量 `0`，`.draft-toolbar` 直接展示「Word 预览」/「PDF 预览」，画布题号为干净的 `第1题`~`第6题`；动画人物成功拖动 `dx=-262px, dy=-182px` 并停留在落点且未误开弹窗；点击后正常弹出「AI 调版式」小对话框且完全在视口内；控制台报错 `0`，网络失败 `0`。 |

- 截图证据：`browser_evidence/5ac78a37-067c-4b2d-8cca-d259cc1093c9/final_step_14.png`。
