# 专项修复验收报告：DSH 多模态读图放行、`.doc` LibreOffice 转换、B 方案局部原位替换与前端解锁（2026-11-20）

## 1. 修复内容

1. **DSH 自定义模型（含 `gpt-6-astra:balanced`）放行图像与 PDF 渲染**：
   - [tool_policy.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/agent_runtime/dsh/tool_policy.py) 与 [launch.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/agent_runtime/dsh/launch.py)：在临时 `$DSH_HOME/cordis.patch.yml` 中为 `llm-deepseek` 插件声明当前模型的 `inputModalities: ["text", "image"]`（受限与非受限角色统一生效，可通过 `ZHIJUAN_MODEL_SUPPORTS_IMAGE=0` 关闭），解决 DSH 本地拦截 `model "gpt-6-astra:balanced" does not declare image input` / `does not accept images` 的问题。
2. **`.doc` / `.rtf` 模板支持 LibreOffice 自动转 `.docx`（保留原件 + sha256 缓存）**：
   - 新增 [legacy_doc_source.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/legacy_doc_source.py)，接入 [storage.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/material_understanding/storage.py)、[input.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/input.py) 与 [draft_word_preview.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/draft_word_preview.py)：上传 `.doc` 模板时自动通过 `legacy_to_docx` 生成 `.docx` 工作底稿存入模板源，同时在读取阶段兼容已上传历史 `.doc` 会话。
3. **B 方案：原模板局部大题原位替换，未修改大题及原图/密封线原样保留**：
   - 新增 [partial_sections.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/partial_sections.py)，并更新 [markers.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/markers.py)、[layout.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/layout.py)、[safety.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/safety.py)、[metadata.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/metadata.py)、[render.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/render.py)、[quality.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/quality.py)、[\_\_init\_\_.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/__init__.py) 与 [word_quality.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_quality.py)：
     - 支持纯中文序号大题（`一、~九、`）与 `第X部分` 分区标题模板；
     - 当初稿大题数为原模板真子集时，仅原地替换匹配大题对应的 XML 区间，完整保留其余未修改大题、分区标题、原有配图与卷头密封线文本框，同时保持 4D OOXML 树与精确图片数门禁。
4. **前端「已选第null题」/`·` 修复与 `PARTIAL` 初稿下一步解锁**：
   - [paperOutline.ts](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/paperOutline.ts)、[PaperNodeView.tsx](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/PaperNodeView.tsx)、[DraftQuestionOutline.tsx](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/DraftQuestionOutline.tsx)：缺失 `number_label` 时按卷面顺序展示 `1` / `已选第1题`。
   - [repository_content.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/repository_content.py)、[workbench_draft_routes.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/api/routes/workbench_draft_routes.py)、[apiDraftPaper.ts](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/lib/apiDraftPaper.ts)、[useDraftPaper.ts](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/useDraftPaper.ts)、[DraftPaperStage.tsx](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/DraftPaperStage.tsx)：新增幂等 `POST /v1/workbench/sessions/{sid}/draft-accept-partial`，允许教师在审阅 `PARTIAL` 初稿后点击「按当前内容继续」安全晋升并进入分值/下载流程。

## 2. 验证结果

- **后端单元测试**：`unittest` 11 模块 **75 tests OK**（含新增 [test_doc_partial_inplace_and_dsh_vision.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/tests/test_doc_partial_inplace_and_dsh_vision.py)），Batch 1 `pytest` **17 passed**，前端 `node --test` **6 passed**。
- **前端构建**：`cd apps/web && npm run build`（`tsc -b && vite build`）通过（`2.15s`）。
- **工程门禁**：`tools/check_code_lines.py` **0 maintained files exceed 200 lines**；`tools/project_memory.py check` **PASS**。
- **DSH 本地握手实测（0 付费调用）**：真实 `dsh --profile sdk` 使用 `cordis.patch.yml` 针对 `gpt-6-astra:balanced` 直接放行 `session/prompt` 图像块（`PROMPT_ADMITTED`），无 `does not declare image input` 拒绝。
- **本机服务重载与实时 Word 预览实测**：
  - `launchctl kickstart -k` 重载 `com.zhijuan.local.api` 与 `com.zhijuan.local.worker`，`GET http://127.0.0.1:8000/readyz` 返回 **HTTP 200 `READY`**。
  - `GET /v1/workbench/sessions/5b433553-1696-5d64-bd1d-95ce6d16d89d/draft-word-preview?content_revision=1` 返回 **HTTP 200**（`205,943` 字节 `.docx`），核实包含新出「一、识字写字」「二、基础知识运用」，同时原样保留原 `.doc` 模板的「三、~九、」、卷头与密封线（`班级：`/`姓名：`）。
- **桌面端浏览器只读实测（1280×800，教师角色，未触发写操作）**：
  - 访问 `http://localhost:3000/?session=5b433553-1696-5d64-bd1d-95ce6d16d89d`：左侧目录显示 `1`、`2`；选中第 1 题后标签显示 `已选第1题`；底部主按钮显示 `按当前内容继续` 且可点击；0 控制台报错、0 网络 4xx/5xx（证据截图：`browser_evidence/1729f3ff-cd8a-49dc-96ed-8b2ebcc02631/final_step_8.png`）。
- **未测项**：本次未重新发起真实付费大模型出题任务（仅验证了 DSH 图像块准入握手），也未对当前在线会话点击「按当前内容继续」以免改动你的现场会话状态。
