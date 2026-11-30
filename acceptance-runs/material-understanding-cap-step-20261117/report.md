# 材料理解输出上限 32k 与页面步数显示（2026-11-17）

## 背景

会话 `2e357637-4118-5615-88a9-f0777268d4d4` 上传 `_语文_五六年级模板 (1).docx`（65 KB）后材料理解失败。
任务快照错误为 `DSH_OUTPUT_TRUNCATED`，DSH 运行 `turn/end` 原因为 `max-tokens`；
请求头显示 `maxTokens=8192`、`reasoningEffort=high`，第 6/7 步推理文本分别约 19k/28k 字符，最终 JSON 未输出完即被截断。

## 变更

- `services/material_understanding/runtime.py`：材料理解 `max_tokens` 8192 → 32768。
- `services/agent_runtime/dsh/session_tracker.py`：把 DSH `step/start` 转为受限 `run.step` 活动事件（step 1..100）。
- `services/material_understanding/worker.py`：收到 `run.step` 时把 `current_step` 写回任务快照（限 1..100）。
- `services/workbench/snapshot_feedback.py`：任务反馈投影新增 `step`。
- `apps/web/src/types/conversation.ts` + `WorkbenchTaskOverlay.tsx`：处理中显示“处理中 · 第 N 步”。
- `services/material_understanding/repository.py` + `services/public_errors/jobs.py`：
  `DSH_OUTPUT_TRUNCATED` 保留错误码并显示“模型输出达到长度上限，本次结果未应用；已有内容保留。”，不再只显示通用失败文案。

## 验证

- `tests/test_dsh_step_progress.py`：5 项通过（step 事件映射、非法 step 忽略、跨 session 忽略、反馈投影边界、适配器 max_tokens=32768）。
- `tests/test_office_error_projection.py`、`tests/test_material_understanding*.py`、`tests/test_dsh_step_progress.py`：17 项通过。
- 前端 `npm run build` 通过；`tools/check_code_lines.py` 0 超限。
- 服务已重载（API/worker），`/readyz` = READY，无活动任务时重载。

## 未验证

- 尚未真实重试该文件：32768 是否足以覆盖本次推理+JSON 输出、以及页面步数在真实运行中的刷新频率，需教师点击“重试理解材料”后核验。
- 若仍截断，下一步是将 reasoning effort 降到 medium 或继续提高上限（历史记录中学生作者曾需 65536）。
