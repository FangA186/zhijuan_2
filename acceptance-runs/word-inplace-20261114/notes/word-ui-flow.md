# 先初稿后评分（draft_first_v1）学生 Word 打印/下载 UI 流程测绘

日期：2026-11-14。范围：只读排查，未改任何源码，未发模型/网络请求，未做浏览器实测（页面行为均标“浏览器未验证”）。
工作区 HEAD=main 且存在大量未提交改动；`FinalizeDownloads.tsx`、`DraftPrintPreview.tsx`、`useDraftPaper.ts`、`apiDraftPaper.ts` 本身为未跟踪文件（`git status ??`），本文件只记录事实，不构成实现方案。

## (a) 用户可见流程（file:line）

入口：`apps/web/src/pages/conversation/WorkbenchFlow.tsx:31`、`:92` —— `snapshot.workflow_mode === 'draft_first_v1'` 时整页切到 `DraftSixStepFlow`，六步为 教材与要求 / 考试设置 / AI 出题 / 初稿编辑 / 分值与检查 / 定稿下载（`sixStepState.ts:4`）。

| 步骤 | 组件链 | 下载/打印能力 |
| --- | --- | --- |
| 3 初稿编辑 | `DraftSixStepFlow.tsx:58` → `DraftPaperStage.tsx:32` → `DraftWorkspaceTools` | 工具栏 tab「试卷编辑 / 打印预览」（`DraftWorkspaceTools.tsx:11-14`），点「打印预览」打开 520px 弹窗 |
| 4 分值与检查 | `DraftSixStepFlow.tsx:59` → `DraftScoringStage.tsx:22` → `CustomerFinalizePanel stage="review"` | 无直接下载：`stage==='review'` 时确认按钮被隐藏（`CustomerFinalizePanel.tsx:28-29,55-64`），仅「版式与打印设置」折叠区（`:26`）和「运行AI质量检查」（`:28-29`） |
| 5 定稿下载 | `DraftSixStepFlow.tsx:60` → `FinalizeWorkspace.tsx` | 「核对新版预览」/「定稿文件」两个视图，由 `switchView()` 切换（`FinalizeWorkspace.tsx:34-44,60`） |

补充事实：`DraftArtifactPanel`（“下载初稿 Word/PDF”按钮，`DraftArtifactPanel.tsx:24-28`）在六步流程中不可达——唯一调用方 `CustomerFinalizePanel.tsx:68` 只在 `stage !== 'review' && confirmed` 渲染，而六步流程只传 `stage="review"`。`DraftPreviewFiles.tsx` 已无任何引用（死代码）。

### 1) 打印预览弹窗（520px，学生 Word/PDF 主入口）

- 容器：`DraftWorkspaceTools.tsx:15` `WorkbenchDialog className="draft-tool-dialog draft-print-dialog"`；标题「打印预览」`:16`；内容 `DraftPrintPreview paper={paper} draft={draft}` `:17`。`WorkbenchDialog.tsx:7-35` 用原生 `<dialog>.showModal()` + gsap 进出场（`:3-5,22-27`），点遮罩/`[data-dismiss]` 关闭（`:32-35`）。
- 两个选择按钮（顺序固定 docx→pdf）：`DraftPrintPreview.tsx:38` `(['docx','pdf'] as const).map(...)`；标签「Word 预览 / 生成并下载可编辑文档」「PDF 预览 / 生成并下载打印文件」`:44-45`；样式 `min-h-24`、`sm:grid-cols-2` `:37,42`。
- 按钮状态：`disabled={!!reason || !!format}` `:40`。`reason` 优先级 `:33-35`：只读角色→「当前角色只读，请由教师生成文件。」；排版复核 PAUSED→「请先确认是否继续排版复核。」；visual_review UNKNOWN→「复核结果待核对，请刷新状态。」；无内容→「请先生成试卷内容。」；busy→「当前任务处理中，请完成后再生成。」。`locked` ref 防连点（`:14,22-23,29`）。
- 点击语义：Word/PDF 不是“同一文件的两个导出”，而是**两次独立生成请求**：`generate(choice)` `:21-30` → `draft.buildPreview(choice)`（`useDraftPaper.ts:130-139`）→ `referencePrintPreview(api, sid, format, pdfReference, key)`（`lib/referencePrintPreview.ts:15-64`），成功后自动 `downloadPreview(...)` 并给出「已发起下载，请在浏览器下载列表中打开文件。」`:19`。
  - 源为 PDF/图片（`draft.pdfReference`）时：`buildDraftArtifacts(..., kinds=['student_docx','student_pdf'], confirmation=null, authorize_model=false, pdfLayout=true)`（`referencePrintPreview.ts:22-29`）；**一次请求就同时产出 Word 与 PDF**，随后只等待所选 format 的 artifact。
  - 源为 Word（非 PDF）时：要求 `spec.layout_preferences.source === 'reference_major_layout_v1'`，否则抛「缺少可用的原卷版式，请回到考试设置核对参考卷。」`referencePrintPreview.ts:31-32`；已有同版本 COMPLETED+PASS 预览则直接复用 `:36-40`，否则 `rebuildDraftLayout(...)`/`prepareDraftLayout(...)` `:41-45`；轮询 job（1.5s×240 次）等 COMPLETED，且机械检查/视觉复核双 PASS、renderer_current 才行 `:46-63`。
- 进度/刷新：弹窗内没有百分比进度条，只有单行 status `DraftPrintPreview.tsx:52`「正在生成 Word/PDF，完成后自动下载…」；排版复核状态 `PrintLayoutReview.tsx:20-35`（`labels` `:4-5`，含 PAUSED 继续按钮（消耗 tokens 提示 `:29-34`）与「刷新状态（不调用模型）」`:36-37`）。数据刷新靠 `getWorkbenchSession`+`getDraftPaper` 轮询（`referencePrintPreview.ts:16,61`，pause 默认 1.5s）与 `waitForPreview`（`lib/draftPreview.ts:15-25`，120 次）。
- 错误/未知：`generate` catch → `setError` `DraftPrintPreview.tsx:28`；`role="alert"` 显示 `error || draft.error` `:53`；`useDraftPaper.ts:55-57` 把请求异常转成「操作失败，请重新读取后核对」并刷新状态、绝不自动重发；`buildPreview` 失败返回 `null`（`useDraftPaper.ts:131-138`）所以失败原因主要落在 `draft.error`。

### 2) 定稿下载页（第 5 步）

- 派生状态集中在 `finalizeState.ts`：文件组顺序 `FINAL_FILE_GROUPS`「学生试卷 / 答题卡 / 参考答案与评分标准」`:3-7`；kinds 顺序 **docx 先于 pdf** `:8`；题卡合一时删掉答题卡并改名 `:15-16`；`layoutApplied` `:28-30`；`confirmation` `:31-33`；`artifacts` 只取当前 confirmation + 当前内容/评分版本 `:36-38`；`allReady` `:39`；`building`（QUEUED/BUILDING）`:40`；`layoutRunning` `:41`；`scoreReady` `:42-44`；`layoutReason` `:47-59`；`confirmReason` `:60-61`；`step` `:62`。
- 下载列表 `FinalizeDownloads.tsx`：`ready` 计数 `:6`；每组渲染 `state.fileGroups` `:8`；`['docx','pdf'].map` → READY 且有 `download_url` 渲染 `<a download aria-label="下载{组名} {Word|PDF}">` `:10-12`；否则渲染 `<span>`「{Word|PDF} · {失败|已过期|生成中|待生成}」并带 title（无 artifact →「待生成」，STALE→「当前文件已过期」，`:13`）；每组 error 汇总 `role="alert"` `:15`；进度「已完成 ready/finalKinds.length 份，可先下载已完成的文件。」`:17`；成功「N 份文件均已生成，可以下载。」`:18`。
- 生成按钮 `FinalizeFiles`（同文件 `:22-34`）：`missingKinds` 为 `state.finalKinds` 中未 READY 的 `:25`；顶部显示当前确认版本 `:27`；只读提示 `:28`；正文说明 `:30`；按钮 `disabled={draft.readOnly || draft.busy || state.building}` `:31`，文案「文件正在生成… / 生成未完成的文件 / 生成定稿文件」`:32`；点击 `draft.build(missingKinds, confirmation_id)`。
- 三步引导 `FinalizeSteps.tsx`：步骤状态文案 `:43`；`prepare()` `:33-38`（pdf→`preparePdfLayout()`；standard→`build(['student_docx','student_pdf'], null)` `:35`；reference→`rebuildLayout`/`prepareLayout`）；步骤 1 按钮与禁用 `:50-51`，help 文案 `:52-53`；步骤 2 勾选/定稿 `:69-72`；第 1 步内嵌版式选择 `FinalizeLayoutChoice.tsx:10-21`（题卡合一时「标准排版」被禁用并提示「题卡合一需沿用参考卷版式」`:15`）。
- 预览区 `FinalizePreview.tsx`：tab「原卷参考 / 新版预览 / 定稿文件」`:33-35`；url 选择 docx 优先（pdf 模式反之）`:19-23,36-39`；`label`/`note` `:42-45`；预览链接「打开 Word 预览 / 打开 PDF 核对分页」`:76`。

## (b) API 请求构造（apps/web/src/lib/apiDraftPaper.ts，`export const api = new ApiDraftPaper()` 见 lib/api.ts:6）

| 方法（行号） | 请求体 | 后端 |
| --- | --- | --- |
| `prepareDraftLayout(id, version, key)` `:22-24` | `{target_version: version, authorize_model: true}` | POST `/v1/workbench/sessions/{sid}/layout-jobs`，`LayoutRequest(ModeRequest){authorize_model: StrictBool}` `services/api/routes/workbench_draft_layout_routes.py:12-13,23-30`，`authorize_model!==true`→422 |
| `rebuildDraftLayout(id, version, jobId, key, allowContentRebind=false)` `:16-18` | `{target_version: version, allow_content_rebind: <bool>, authorize_model: <bool>}`（前端把 authorize_model 设为 `allowContentRebind`） | `/layout-jobs/{job_id}/rebuild` `:94-104` |
| `continueDraftLayoutReview(...)` `:25-29` | `{target_version, content_revision, candidate_sha256, authorize_model: true}` | `/layout-jobs/{job_id}/continue-review` `:63-79` |
| `adoptDraftLayout(id, version, jobId, key)` `:30-32` | `{target_version: version}` | `/layout-jobs/{job_id}/adopt` `:82-85` |
| `selectStandardLayout(id, version, key)` `:19-21` | `{target_version: version}` | `/standard-layout` `:88-91` |
| `buildDraftArtifacts(id, version, kinds, confirmationId, authorizeModel, key, pdfLayout=false)` `:91-95` | `{target_version, confirmation_id, kinds, authorize_model, ...(pdfLayout ? {reference_pdf_layout:true} : {})}` | POST `/sessions/{sid}/artifact-jobs`，`ArtifactRequest{reference_pdf_layout:StrictBool=False, confirmation_id, kinds 1..6, authorize_model}` `services/api/routes/workbench_draft_delivery_routes.py:25-29,50-64` |

关键结论（对齐问题“是否发送 skip_visual_review / reuse_proposal / format？”）：

- 前端**不发送** `format`、`skip_visual_review`、`reuse_proposal`、`reuse_visual_edits`。这些是服务端 `job['input']` 内部字段：`skip_visual_review` 来自 rebuild 预算（`services/draft_first/repository_layout.py:64`、`layout_continuation.py:19`，`layout_worker.py:58` 消费）；`reuse_proposal`/`reuse_visual_edits` 由 rebuild 复用旧映射写入（`repository_layout.py:78-83`）；创建 layout job 的请求体只有 `target_version`+`authorize_model`，**没有任何“只要 Word”参数**。
- 产物 kinds 语义：`student_docx` 与 `student_pdf` 在 worker 内独立循环生成（`services/draft_first/artifact_worker.py:36-68,52`），PDF 由 docx 转出；仅 `reference_pdf_layout=true`（PDF 参考版式）时强制 `set(kinds) == {'student_docx','student_pdf'}` 且不允许 confirmation（`services/draft_first/repository_artifacts.py:35-37`）。
- 下载地址：`download_url` 只在该 artifact 状态 READY 时下发 `/v1/workbench/sessions/{sid}/draft-artifacts/{artifact_id}`（`services/draft_first/repository_read.py:44-48`），下载路由带完整性校验（`workbench_draft_delivery_routes.py:67-82`）；前端统一 `api.resolveTemplateUrl`（`lib/apiRegionalTemplates.ts:192`，经 `ApiWorkbench` 继承）。

## (c) 刷新后的状态恢复（layout job / 过期 / 未知）

- 前端**不持久化也不读取** `layout_job_id` / `draft_layout_job_id`（全仓 `apps/web/src` 无这两键）。这两个键只存在于后端 session state：`services/draft_first/repository_layout.py:86`、`repository_layout_continue.py:85`。
- 恢复方式：`useDraftPaper.ts:29-40` 挂载时及 `enabled/session_id/version/task.version` 变化时 `api.getDraftPaper(sid)`；`paper.layout.job`/`paper.layout.selected` 由后端 `public_layout` 现算（`repository_read.py:11,29`；`layout_state.py:28-51`，`selected.stale` 在 `:38` 现算），所以刷新后“运行中/已完成”都是重读而非本地复原。
- 轮询：`useDraftPaper.ts:41-45` 仅当 job 状态 QUEUED/RUNNING 时 1.5s 刷新；会话层在任务活跃时用 SSE（`useConversation.ts:67-84`）加 5s 兜底定时器 `useConversation.ts:78` 刷新 snapshot，version/task.version 变化再触发 `useDraftPaper` 重读；`DraftPreviewFiles.tsx:11-22` 有 2.5s 产物轮询（死代码）；弹窗内由 `referencePrintPreview` 自己轮询。
- 过期展示：后端把 READY 但版本/绑定不匹配的 artifact 投影成 `STALE`（`repository_read.py:49-54`），对应 UI「已过期」（`FinalizeDownloads.tsx:13`、`DraftArtifactPanel.tsx:36`）；`previewArtifact` 抛「试卷已更新，本次文件已过期，请重新生成。」（`lib/draftPreview.ts:8-10`）；`draftPreviewState` STALE 文案（`lib/draftPreviewState.ts:17-19,30-31,36`）；`finalizeState.layoutReason`「题目已更新，旧预览已过期…」（`finalizeState.ts:51`）；已采用版式过期 `DraftLayoutPanel.tsx:22`；版式摘要枚举 `DraftLayoutStatus`（`lib/draftLayout.ts:1`）。
- 未知/待核对：RECONCILING 有独立文案（`finalizeState.ts:49,53`、`DraftLayoutPanel.tsx:31`、`draftPreviewState.ts:33`）；视觉复核 UNKNOWN 显示「复核结果待核对」「本次实际用量待核对，不按零消耗处理」并只给「刷新状态（不调用模型）」(`PrintLayoutReview.tsx:5,27,36-37`)。

## (d) 最小 UI 改动点（只列位置与风险，未实现）

1. **kinds/文件集（决定“PDF 不生成”）**：`finalizeState.ts:8`（`FINAL_KINDS`）、`:17`（`finalKinds`）、`:39`（`allReady`）、`:62`（step）是唯一计数/完成判定来源；`FinalizeFiles.tsx:25,31-32` 与 `FinalizeDownloads.tsx:6,17-18` 均从 `state.finalKinds` 派生，改这里即可让列表只含 Word，且 PDF 行天然落到「待生成」（`:13`），无需新状态枚举。
2. **生成动作**：`FinalizeSteps.tsx:35`（standard 预览写死 `['student_docx','student_pdf']`）、`FinalizeDownloads.tsx:31-32`（`draft.build(missingKinds,…)`，其 `draft.build` 在 `useDraftPaper.ts:127-129`，`authorizeModel` 取决于是否含 `teacher_*`/答题卡模板）；注意 Word-only 若仍含 `teacher_answers_docx` 仍会调模型。
3. **弹窗按钮**：`DraftPrintPreview.tsx:38-47` 把 PDF 按钮换成不可点状态行（「PDF · 未生成」），状态行 `:52`、禁用原因 `:33-35` 就地扩展；**不要动** `generate/download`（`:15-30`）与轮询语义。
4. **文案/状态渲染组件**：本流程不用 `StatusBadge`（全仓 grep 仅 exam-editor/job-progress/review 页面使用），状态是普通 `<span>` + lucide 图标 + 内联三元（`FinalizeDownloads.tsx:12-13`、`DraftArtifactPanel.tsx:35-37`、`DraftPrintPreview.tsx:52`）；不存在 `NOT_GENERATED` 枚举，`DraftArtifact.status` 仅 `QUEUED|BUILDING|READY|FAILED|STALE`（`types/draftPaper.ts:57-63`），“未生成”靠 artifact 缺失表达（`draftPreviewState.ts:13-15,29-41`）。
5. **预览区**：`FinalizePreview.tsx:19-24,33-39,42,45,76` 的 docx/pdf 优先级与 tab 可用性；`FinalizeSteps.tsx:43,47-56` 步骤状态文案。
6. **窄屏 CSS（可选）**：`draftPrintPreview.css:1` 追加 `overflow-y:auto`（现有 `max-height:calc(100dvh - 32px)` 无滚动，390 视口内容多时会截断）。

风险：
- `finalizeState.ts:34` 的 `pdfMode` 分支要求 `pdfPreview` 存在才 `prepared`，PDF 源会话（`reference_pdf_major_v1`）天然无法 Word-only；且后端确认前强制两份**预览** artifact READY（`services/draft_first/pdf_layout_binding.py:29-38` + `repository_confirmation.py:29-30`），`reference_pdf_layout` 产物请求也强制两 kinds（`repository_artifacts.py:35-37`）。因此 Word-only 路径只能覆盖 `standard_draft_v1` 与 `reference_major_layout_v1` 源，否则需后端契约变更。
- 参考 Word 源的版式 job 本身**总是**同时渲染 docx+pdf 预览（`services/draft_first/layout_preview.py:78-90`），故“版式预览阶段绝不产生 PDF”在现有后端不可达；可做到的是“最终交付只生成 Word”。
- 改 `allReady` 后旧的 PDF 定稿 artifact 仍留在 `paper.artifacts`（`finalizeState.ts:36-38` 已按 confirmation 过滤，不会误显示，但历史记录 `DraftArtifactPanel.tsx:43` 若复用需核对）。
- 行为变更按 AGENTS 需真实浏览器桌面+390 窄屏验收，本报告未做，不可据此称页面完成。

## (e) 前端测试清单（tests/frontend_*.test.mjs；只跑 node --test，无网络/模型）

| 文件（行数） | 覆盖对象 | 用例数/结果 |
| --- | --- | --- |
| `frontend_draft_preview.test.mjs` (34) | `lib/draftPreview.ts`（previewArtifact/waitForPreview/downloadPreview） | 6，PASS。用例：waits for exactly the newly requested file…; rejects expired content and missing artifacts; failed generation preserves the server reason; timeout never resubmits…; network failure is surfaced…; download HTTP errors do not save an error body… |
| `frontend_draft_preview_state.test.mjs` (36) | `lib/draftPreviewState.ts` | 7，PASS。用例：restores persisted PDF/image or standard artifact…; restores Word reference candidate…; does not reuse old content, scores, bindings or renderer; shows latest failure…; empty, queued, building and missing URLs are distinct; interrupted artifact task does not stay spinning; final files and other formats do not masquerade… |
| `frontend_reference_print.test.mjs` (52) | `lib/referencePrintPreview.ts`（弹窗 Word/PDF 生成主逻辑） | 9，PASS。用例：Word preview reads fresh version…; layout failure never falls back to standard export; missing PDF, stale renderer and changed content are blocked; PDF reference explicitly requests source-layout binding…; admission conflict is not automatically replayed; failed local render reuses mapping…; pause and unknown restore state…; completed reviewed same-version candidate downloads without a new job; mechanical FAIL or missing visual pass cannot download |
| `frontend_finalize_workflow.test.mjs` (105) | `finalizeState.ts` + `finalizeAction.ts` | 15，PASS（含 confirmation without a valid adopted layout…、PDF reference requires both current student preview formats…、combined paper exports four files…、adopt 先于 confirm 的三个重试用例） |
| `frontend_draft_panels.test.mjs` (73) | `CustomerFinalizePanel`（`DraftArtifactPanel` 被 stub） | 4，PASS |
| `frontend_draft_layout.test.mjs` (68) | `lib/draftLayout.ts` `draftLayoutSummary` | 6，PASS |
| `frontend_draft_workspace.test.mjs` (35) | 步骤导航/评分面板（`CustomerFinalizePanel` 组件） | 4，PASS；含「review step cannot silently finalize or download」 |
| `frontend_draft_roots.test.mjs` (25) | `DraftPaperStage` 渲染顺序 | 2，**pre-existing FAIL**：`Unexpected dependency gsap`（`WorkbenchDialog.tsx:3-5` 导入 gsap，`tests/frontend_file_mentions_harness.mjs:14-19` 未 stub 依赖），与本次排查无关且非本轮改动引入 |

实测命令与结果：`node --test tests/frontend_draft_preview_state.test.mjs tests/frontend_draft_preview.test.mjs tests/frontend_reference_print.test.mjs` → 22/22 PASS；`node --test tests/frontend_finalize_workflow.test.mjs tests/frontend_draft_panels.test.mjs tests/frontend_draft_layout.test.mjs tests/frontend_draft_workspace.test.mjs tests/frontend_draft_roots.test.mjs` → 28 pass / 1 fail（即上表 gsap 载入失败，单独跑亦复现）。

相邻但非本流程：`frontend_missing_layout_entry.test.mjs`（3，候选预览走 session 绑定端点）、`frontend_print_isolation.test.mjs`（6，非 draft-first 的学生打印隔离）、`frontend_docx_preview_styles.test.mjs`（2，`FinalizeDocument` 预览样式）。**缺口**：没有任何测试挂载 `DraftWorkspaceTools` / `DraftPrintPreview` / `WorkbenchDialog`（harness 无 gsap stub），520px 弹窗的按钮禁用/文案/390 窄屏行为无组件级回归；定稿 UI 只通过 `finalizeState`/`finalizeAction` 的纯函数测试覆盖。

## (f) CSS/窄屏定位

- 弹窗 520px：`apps/web/src/pages/conversation/draftPrintPreview.css:1` `.draft-tool-dialog.draft-print-dialog{width:min(520px,calc(100vw - 32px));padding:24px;max-height:calc(100dvh - 32px)}`；唯一窄屏规则 `:3` `@media(max-width:480px){padding:20px}`。并被两处基础样式覆盖/叠加：`draftWorkspace.css:69`（`.draft-tool-dialog` 默认 900px/85dvh）与 `workbenchTheme.css:67,71`（`.wb-dialog` max-height 88dvh、`max-width:calc(100vw-32px)`、600px 时 padding 20px/max-width-24）。
- 390px：仓库**没有 390px 断点**；`draftWorkspace.css:78` 的 390px 是 ≥1600px 桌面三栏宽度，不是窄屏规则。390px 是验收视口，实际生效断点为 480（`draftPrintPreview.css:3`）、600（`workbenchTheme.css:71`、`finalizeWorkspace.css:107-125,142`）、800（`draftWorkspace.css:79`、`workbenchSurfaces.css:53`）、1000（`finalizeWorkspace.css:100-106,128-139`）。
- 390 视口下代码层面的薄弱点（浏览器未验证）：弹窗宽度≈358px，内边距 24×2→可用约 310px；`width` 定义了 `max-height` 但 `.draft-tool-dialog`/`.wb-dialog` 均无 `overflow-y:auto`，`DraftPrintPreview` 的两个 `min-h-24` 按钮 + `PrintLayoutReview` 问题列表 + 状态行在竖向空间不足时会被裁切而非滚动（问题列表自身有 `max-h-40 overflow-auto`，`:23`）。Word/PDF 按钮在 <640px 由 `grid-cols-1`（`DraftPrintPreview.tsx:37`）堆叠，文案较长会换行但不会横向溢出。定稿列表窄屏已适配：`workbenchSurfaces.css:43-47`（`.wb-final-files{max-width:820px}`、`.final-file-group{min-height:66px;flex-wrap:wrap}`、`.final-file-formats{margin:0}`）与 `finalizeWorkspace.css:81`（`flex-wrap:wrap`）、`:84`（error `overflow-wrap:anywhere`）。

## (g) 阻塞项（Word 已生成 / PDF 未生成）

1. 后端：PDF 参考版式（`reference_pdf_major_v1`）**确认前**必须存在当前版本的 `student_docx`+`student_pdf` 未确认预览 artifact（`pdf_layout_binding.py:29-38`、`repository_confirmation.py:29-30`）；`reference_pdf_layout` 请求也强制两 kinds（`repository_artifacts.py:35-37`）。→ PDF 源会话无法走 Word-only。
2. 参考 Word 版的 layout job 恒定产出 docx+pdf 两份预览（`layout_preview.py:78-90`），所以打印预览阶段“不产生 PDF”不可达；Word-only 只能做到最终交付 kinds 只含 `*_docx`（`finalizeState.ts:8/17`、`FinalizeSteps.tsx:35`、`FinalizeDownloads.tsx:31-32`）。
3. 强制先“采用版式→确认”才能下载定稿：`finalizeState.ts:28-38`（`layoutApplied`+`confirmation` 才产生 `artifacts`）、`finalizeAction.ts:7-24`（`adoptDraftLayout` 成功后才 `confirmDraft`）；初稿阶段可下载文件只走 step3 弹窗（`referencePrintPreview`，非定稿、无需确认但需版式检查 PASS）。
4. `buildPreview` 对 `standard_draft_v1` 会抛「缺少可用的原卷版式」（`referencePrintPreview.ts:31-32`），弹窗 Word/PDF 按钮在标准排版会话不可用——Word-only 若想复用弹窗需另行分支。
5. 组件级测试空白：`DraftWorkspaceTools`/`DraftPrintPreview` 无测试挂载（gsap 依赖未 stub），改弹窗需先补 harness stub（`tests/frontend_file_mentions_harness.mjs:14-19`），否则只能靠浏览器验收。
