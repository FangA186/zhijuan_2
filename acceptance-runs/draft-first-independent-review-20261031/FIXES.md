# DEV-25 独立审查 F1–F5 修复说明

日期：2026-10-31。对照 `REVIEW.md` 的 5 项可复现缺陷逐项修复；未改业务语义外的任何约定，未做 DDL、未调用计费模型、未重发 95d6 任务。

## F1 地区格式不一致 — 已修复
- 前端 `ConversationRegionField` 提交“省市拼接字符串”；后端仅接受 `{province_code,city_code,data_version}` 对象。
- 修复：`services/draft_first/input.py` 新增 `_resolve_region`，字典走 `validate_region`，字符串按可信目录（城市名或“省+市”）唯一匹配后返回受信对象；`_values` 改用它。
- 证据：`tests/test_draft_review_fixes.py::test_region_label_string_resolves_to_trusted_object`（字符串→对象、空值/不存在拒绝）；`reproduction.json` 中 `region_form_rejected` 已不再报地区错误。

## F2 重试换 operation_id 导致重复调用 — 已修复
- `useDraftPaper.operate` 之前先生成 `operationId`，`run` 又另设 `pending.key`，API 用 `operationId` 而非传入 key。
- 修复：在派发前冻结 `pending.key` 作为唯一 `operation_id`，`run` 复用同一 key；失败保留、成功清除。
- 证据：`retry-probe.mjs` 复跑 `idempotency_key_changed: false`，两次同操作 `operation_id` 相同。

## F3 答题卡跳过子题 — 已修复
- 原 `answer_sheet_docx` 遇 `subquestion` 直接 continue。
- 修复：按父题→子题层级渲染，父题作标题、每个子题独立编号（1(1)/1(2)）、选项与作答区。
- 证据：`tests/test_draft_review_fixes.py::test_answer_sheet_keeps_each_subquestion_number`；`reproduction.json` 中 `subquestion1_present/subquestion2_present` 均为 true。

## F4 独立评分不显示分值 — 已修复
- 原 `_render_node` 仅对 question/subquestion 使用 `score_labels`；独立评分绑定 paragraph/section 时只写文字不写分数。
- 修复：非题目节点也在其标签后附分值（如“书写评价（2分）”）；答题卡独立栏改为公开说明+分值而非内部 ID。
- 证据：`tests/test_draft_review_fixes.py::test_independent_score_is_visible_in_confirmed_student_paper`；`reproduction.json` 中 `two_points_visible: true`。

## F5 manifest 与 DOCX 书签不一致 — 已修复
- manifest 用 `draft_<node_id>`，渲染用 SHA1 短名。
- 修复：`repository_read._manifest` 统一调用 `docx_helpers.node_bookmark`。
- 证据：`tests/test_draft_review_fixes.py::test_manifest_bookmark_matches_rendered_docx`；`reproduction.json` 中 `manifest == renderer` 且 `manifest_exists_in_docx: true`。

## 回归结果
- 离线 unittest：36 项通过（新增 `tests/test_draft_review_fixes.py` 4 项）。
- 前端组件测试 5 项通过；前端 tsc+vite 构建通过；`check_code_lines` 0 越界；`project_memory check` PASS。
- 审查方 `reproduce.py` / `retry-probe.mjs` 复跑，缺陷均消失或转为预期值。

## 仍待独立验收（未因本次修复而改变）
- 真实浏览器四阶段、390px、按钮禁用/网络/刷新/控制台。
- 真实 Word/PDF 逐页视觉与可编辑性。
- PDF render_manifest 的 page 区域映射仍为 null（本项未在 F5 中混称已解决）。
- 生产 DDL/发布、95d6 旧任务、BUG-20261030-005 的 Notion 同步。
