# 生成中实时 Word 预览：浏览器验收（2026-10-28）

## 环境
- Web：`http://localhost:3000/?session=<id>`（Vite dev，apps/web）
- API：`http://127.0.0.1:8000`
- 会话：长郡 `1087af28-de05-5df6-bd6f-6c7993ad34d3`

## 已验证
- 生成中预览面板显示“实时 Word 预览（生成中）/ 不是最终版式”，内部为**真实 DOCX**（docx-preview 渲染）A4 白纸；
- 文档标题为“2026年高二暑假作业检测试卷”，按章节与题号顺序显示；材料组子题递归编号；首句不再重复；
- 顶部“题目进度 25 / 25”，文档内“单元进度 9 / 9”；
- 面板可“收起/展开”，内部滚动，1280px 与 820px 宽度下均未挤走输入框；
- 成卷后入口仍保留：会话页底部（输入框上方）显示“Word 预览（当前生成结果）”，可展开查看，见 `preview-entry-completed.png`；
- 预览复用原卷 DOCX 的样式与页面设置（正文宋体/原字号、页边距、页眉部件），比首版更接近原卷；
  但仍不包含原卷的分栏、答题框、评分标注和页码字段；
- 接口 `GET /v1/workbench/sessions/{id}/live-document` 返回 DOCX；同 ETag 再请求返回 304；
- `pytest tests/test_live_document.py -q` 5 项通过；`npm run build` 通过（docx-preview 独立 chunk）。

## 截图
- `live-preview-wide-1280.png`（复用原卷样式的版本）
- `live-preview-narrow-820.png`

## 收起/展开与页脚
- 曾出现“收起后再展开空白”：折叠时组件把 DOCX 容器卸载，重新展开时 ETag 返回 304，导致没有重新渲染。
  已改为折叠只隐藏、不卸载容器；CDP 实测收起→展开后 `.live-paper` 仍有内容（children=4）。
- 预览不再显示原卷页脚字段（避免出现“第1页 共1页”这类假页码）。

## 诚实说明（未验证项）
- 截图时该会话已完成生成；为让面板出现，临时把 workflow stage 设为 `planning`，截图后已恢复 `completed`。因此本次验证的是**渲染、布局、折叠、响应式**，**没有观测到真实生成中“每完成一题自动新增”的增量过程**；增量刷新逻辑（按 `task.completed_questions` 触发 + 5 秒轮询）需在真实生成任务时复测。
- 该会话 `task.completed_questions` 已是 25，面板显示满进度；部分完成时的占位由单测覆盖（`test_partial_generation_marks_pending_slot`）。

## 英语词表关闭
- 湖南/三年级英语 guidance 已无“本次可参考的英语词表页选择”，显示“词表页功能已关闭……”；
- `POST /v1/curriculum/vocab/upload` 返回 410（`tests/test_vocab_upload.py`）；
- 前端英语配置页已移除词表画廊/上传入口（`EnglishScopeConfig.tsx`），未单独打开旧版 setup 页截图，标记“页面未实测”。
