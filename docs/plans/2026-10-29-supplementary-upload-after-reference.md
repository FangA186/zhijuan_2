# 已有参考卷后追加补充资料方案

状态：后端已实现、前端已接线；待 API 重启与真实浏览器验收。日期：2026-10-29。

### 实现进度（2026-10-29 晚）

已落地：

- `services/workbench/supplementary_append.py`：会话已有可用参考卷（`source_purpose=template`、`READY`）时，追加文件保存到同一 `template_id`，以独立 `supplementary` 分组写入现有解析包；不改 `source_revision`、不建参考卷解析任务、不动已保存结构；同时清空 `requirements_interpretation`/`requirements_confirmation`，workflow 置为“补充资料已保存，请重新整理并确认要求”。
- `TemplateDocumentRepository.update_source_bundle`、`TemplateFileStore` 配套（回滚用 `services/template_search/storage_cleanup.py`）。
- `POST /v1/workbench/sessions/{id}/supplementary-uploads`（`services/api/routes/workbench_supplementary_routes.py`）。
- 前端：`uploadPurposeSelection.ts` 增加 `hasReference`；`useUploadPurposes`/`useConversation` 传入；`conversationSend.ts` 在“已有参考卷且本批无参考卷”时改调新接口；`apiWorkbench.uploadSupplementaryWorkbenchFiles`。
- **图片作为视觉输入**：`services/requirements/vision.py` 生成 `vision_inputs`，`requirements_interpreter` 加入 `VISION_ROLES`；图片不再要求先写文字，也不作为可引用文本来源；上限 12 张 / 6MB / PNG·JPEG；教师另填的文字仍作为文本来源。
- 测试：`tests/test_supplementary_append.py`（8 项）+ `tests/test_supplementary_vision.py`（7 项）；真实 Postgres 集成（临时会话，已清理）：
  - 追加 DOCX → 解析包新增 complete 分组 → `collect_sources` 出现 `file:<asset>:0` 文本 → 确认被清空、版本 +1；
  - 追加 PNG（不写文字）→ 视觉清单 1 条 → `collect_sources` 只含 `scope:0`（图片不进文本来源）→ `build_vision_blocks` 对 `requirements_interpreter` 产出 `['text','image']` 两块。

未完成：

- 运行中的 API 仍是旧进程，需要重启才暴露新路由（`/supplementary-uploads`）；
- 真实浏览器（教师角色、桌面/窄屏）未验收；
- 未对用户现场会话 `a8b6c21b-…` 做任何写入。

## 问题与目标

教师在确认要求阶段发现遗漏资料，返回上传阶段，仅选择补充资料时，页面仍提示“请至少选择一份参考卷”。当前会话已有参考卷，却无法单独追加补充材料。

目标：在保留已有参考卷及其解析结果的前提下，允许教师追加补充资料，并让后续 AI 整理要求时读取这些资料。上传本身不自动调用模型。

## 当前原因

- 前端 `apps/web/src/pages/conversation/uploadPurposeSelection.ts` 校验本次待发送附件中的参考卷索引，不考虑会话中已有参考卷。
- 后端 `services/workbench/upload_source_purposes.py` 的结构上传校验要求本批至少有一个参考卷；`services/workbench/uploads.py` 现有入口会创建新的结构解析任务。
- 因此不能只放开前端校验，否则后端仍会拒绝，或错误进入参考卷重解析流程。

## 方案

### 1. 前端：区分首次上传和补充上传

- 根据当前会话中可用的、用途为参考卷的已保存原件判断是否已有参考卷；不以其他会话的文件或已失效文件作为依据。
- 尚无参考卷时，维持现有规则：本批必须明确选择参考卷。
- 已有参考卷且本批全部标为补充资料时，允许单独发送；明确提示“保留已有参考卷，本次只添加补充资料”。
- 用户明确选择本批材料为新参考卷时，继续走现有参考卷修改流程，不将其当成补充资料。
- 上传失败时保留待发送文件及输入文字，允许用户重试。

### 2. 后端：新增仅追加补充资料路径

- 使用独立入口或明确的操作类型，校验会话身份、目标版本、原参考卷可用性、文件类型、数量、大小及幂等键。
- 新文件按 `supplementary` 用途保存并关联到当前会话；复用安全存储、内容哈希及已有补充材料的提取机制。
- 保持当前参考卷、其解析任务与已保存结构；不得创建新的参考卷解析任务、覆盖原件或把补充图片混入卷页。
- 在事务中更新会话和文件引用；失败时不得出现文件已登记但会话未更新等不一致状态。重复请求须返回相同结果，不重复登记。
- 先核对现有解析包、引用读取和附件权限的真实调用链，确定新附件如何进入后续需求理解；不得仅登记文件却让模型看不到内容。

### 3. 需求确认及用户反馈

- 新资料保存后提示：“补充资料已保存，请重新整理并确认要求。”
- 新增材料可能改变考查范围和命题要求：使受影响的需求理解、确认及其下游证据按版本规则失效，明确要求用户重新核对；不要无关地删除或重置已完成的参考卷结构。
- 后续由用户主动触发 AI 理解时，将新增材料纳入本次理解输入。读取失败、图片内容无法理解或材料过长时明确提示及处理状态，不能标记为已完整理解。
- 保留运行中、UNKNOWN 或待核对的历史任务及用量，不自动重发。

## 需要修改和核对的位置

- 前端：`uploadPurposeSelection.ts`、`useUploadPurposes.ts`、`conversationSend.ts` 及对应上传反馈组件。
- 后端：工作台上传 API、`upload_source_purposes.py`、`uploads.py`、文件引用与需求理解输入链路；应优先复用已有附件存储和版本事务。
- 契约：追加补充资料的请求、响应、幂等语义、错误及确认失效规则；需要变更接口时同步相关 contracts 和决策记录。
- 用户现场会话：`a8b6c21b-2234-5611-9f19-4d147918c7df`，已有 PDF 参考卷；待发送图片仍在用户页面中。不要擅自重发或清除用户输入。

## 验收

1. 已有 PDF 参考卷：返回上传阶段，仅选补充图片并发送；文件保存成功，原参考卷及结构版本保持可追溯，未触发参考卷重解析。
2. 返回确认阶段：页面明确提示重新整理并确认；主动调用 AI 后，验证新增附件真实进入理解输入，且已有附件与原要求仍在。
3. 没有参考卷：仅选补充资料仍被阻止，并提供清晰提示。
4. 覆盖多附件、重复请求、重复文件、失效参考卷、版本冲突、上传失败及刷新恢复；验证不同会话文件不可混用。
5. 验证替换参考卷仍走原有路径；已确认需求变更时旧确认和受影响的下游证据不会继续有效。
6. 后端针对性测试和前端构建通过；在真实浏览器以教师角色覆盖桌面及窄屏，检查按钮状态、请求、刷新后结果和控制台，保存验收证据。计费模型调用须先确认用户授权。

## 边界

这是实施方案，尚未修改代码、上传图片或运行模型。不能仅凭文件保存成功认定图片内容已被模型完整理解。遵守项目 `AGENTS.md` 的 Bug 检索记录、变更影响、交接、Notion 同步及任务完成检查要求。
