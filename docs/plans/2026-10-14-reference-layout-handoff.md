# DEV-11 参考卷版式一致性开发交接

> 用户因额度不足要求暂停继续开发/测试，保存交接给下一个 agent。任务未完成，不能宣称版式验收通过。
> 先读本文，再读同目录 `2026-10-14-reference-layout-fidelity.md` 和仓库 AGENTS.md。接手无需重新调查全部历史。

## 1. 用户明确要求

- Word、PDF、图片上传后，最终卷以原件排版为基准，不接受默认单栏重排。上一轮23题11页输出已被用户明确判版式不合格。
- 已批准实现流程图方案。开发子代理指定 **gpt-6-luna**；主验收指定 **gpt-6-astra**。当前对话无法执行中切换自身模型，已明确告知由独立 Astra 子代理验收。接手主对话可直接在模型选择器选 Astra。
- **只验方案内功能；禁止扩展验收、全仓测试、无意义测试；已通过且未变化不重复。**
- 用户最新选择：**先按原图比例复原预览，纸张规格稍后确认。** 不能猜A3/A4、不能把照片双栏擅自当两物理页。允许比例PREVIEW，不允许假称已锁定打印规格。
- 不重做已成功的23题，不触发真实计费模型来测试排版。已有UNKNOWN账本保留，不自动重发。

## 2. 现场与运行状态

仓库 `/Users/fangzengxing/zhijuan_spec_v1_4`，分支 `main`，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`。**大量既有未提交/未跟踪内容，不要reset、checkout覆盖或清理；本轮未提交/推送。**

最新只读状态在 `acceptance-runs/reference-layout-20261014/handoff-state.json`：

- 页面 `http://127.0.0.1:3002/?session=bc1153eb-9fb8-5cdd-aad7-cf849c598478`
- 会话 v26；template `8dd8d078-b4b3-4c22-a2b4-f8b2721ced1c`。
- 旧题生成 job `c7441066-a61b-4c5d-8886-c6a5de2190e7`：COMPLETED，23/23，内容整体REVIEW。006/007曾版本化人工修订至2，其余六组1；不要重生成。
- **本轮版式 job `22bc5045-5ffc-472f-a474-b933c8a24e60`：FAILED**，`layout_preview`违反`workbench_files_kind_check`。代码已修，但**修后未重启/未再次实际Chrome验证**。不要手工把这个失败任务改成功。
- 主worker PID 28833，scheduler PID 28834；API launchctl label `com.zhijuan.local.api`，端口8000，前端3002。
- 无QUEUED/RUNNING任务，无未投递outbox；两个历史任务 `cd5dc588-deb6-4f56-9de5-6943eebe9f60`、`e0e72a9b-f6f0-4320-8695-7d28253a3ead`仍RECONCILING，与本次无关，保留。
- 最后重启记录 `acceptance-runs/reference-layout-20261014/restart-preview.json`。随后还有代码修改，**下次实际操作前重载API/worker/scheduler**。
- DEV08独立环境不要动；PG/MQ/前端无需重启。不要重启全Docker。

## 3. 已有实现与所有权

### 版式提取（Luna）

`services/reference_layout/`：`extract.py`、`assemble.py`、`image_vision.py`、`image_orientation.py`、`image_geometry.py`、`question_labels.py`、`pdf_bbox.py`；调用 `tools/mac_vision_layout.swift`（macOS Vision/CoreImage）；`services/template_documents/source_bundle.py`挂接。

- PDF使用本机`pdftotext -bbox-layout`获得行坐标。
- DOCX读原包页面/样式/source anchors，配合转换PDF定位。
- 图片执行方向候选、矩形/透视候选、颜色过滤辅助OCR、像素/归一化bbox、栏和题号候选。原件保持不变。
- 正确主样本：13/14逆时针90°；15原向。13/14双栏候选，15全宽单栏。主内容顺序13→14→15；manifest/hash仍保持原上传顺序。
- 原卷主编号1–21，q12/q17有子问，展开23叶。不能把生成器全局1–23当参考原编号。
- 物理尺寸未知，canonical保持未知，不用默认A4代替。

### 共享渲染（Luna）

`services/workbench/reference_layout_renderer.py`（当前约200行）、`reference_layout_docx.py`、`reference_layout_docx_source.py`、`reference_layout_docx_expectations.py`、`reference_layout_pdf_check.py`、`reference_layout_preview.py`、`reference_layout_geometry.py`、`reference_layout_element_policy.py`、`reference_layout_content.py`、`reference_layout_errors.py`。

入口：`render_reference_template(lock_record, content, *, source_docx=None, preview=False, preview_mode='layout') -> (docx_bytes, pdf_bytes, fit_report)`。

- blank/generated及直接调用方收敛到同一renderer；最终需LOCKED，核对来源/版式/结构/绑定版本。
- `source_restore`是**教师私有原件识别复原预览**，允许含OCR候选原文、答案或批注，只作对照。任何preview恒PREVIEW、accepted=false；不注册学生文件。
- 像素OCR字号曾误当pt造成半字裁切，已按行框换算并目视修复；仍有内容遗漏和字号差异，见下面阻断。
- Word source package resolver按单DOCX资产hash验证（不是bundle聚合hash），原包保留分节/栏/样式/表格/页眉页脚，映射替换正文。未分类内容、嵌图、脚注尾注等暂不支持对象会明确拒绝，不静默丢弃。
- `layout_admission.py`和生成准入冻结轻量layout fingerprint；不要把OCR原文注入命题spec。旧已完成23题可经显式布局render复用。

### 工作台/API/局部适配（Luna）

- `services/api/routes/workbench_layout_routes.py`、`workbench_layout_candidate_routes.py`、`workbench_layout_models.py`，`main.py`注册。
- `services/workbench/layout_jobs.py`、`layout_workflow.py`、`layout_candidate_review.py`、`layout_binding_suggestions.py`、`layout_projection.py`、`layout_error_projection.py`、`reference_layout_worker.py`、`layout_adaptation.py`及现有repository/snapshot/worker dispatch调用方。
- `apps/web/src/pages/conversation/ReferenceLayoutCard.tsx`、`ReferenceLayoutCorrections.tsx`及api/types/ConversationMessages/ConversationalWorkbench/useConversation集成。
- 路径前缀 `/v1/workbench/sessions/{sid}/reference-layout`：prepare、candidate、lock、render、adapt-overflow；新增会话绑定教师私有预览GET，具体请求schema看routes/models，勿猜参数。
- prepare复用持久jobs/outbox，本地提取，不调用Hermes。JSON快照存候选状态和hash，无迁移。
- 候选逐区域分类/坐标/排除理由/纸型测量/页序校正；建议绑定只精确匹配number_label，重放真实`project_structure`映射并核对冻结plan的kind/score/slot。
- 来源清单hash为按原上传顺序 `sha256('\n'.join(f'{asset_id}:{sha256}'))`；更改显示页序不改manifest。
- 适配只针对overflow组/子题，持久次数上限2，调用现有生成与版本化编辑，旧检查失效；UNKNOWN不自动重发。只跑fake adapter隔离验证，未付费实测。
- 旧11页文件保留并显示“历史排版，尚未通过本次参考版式核对”。

## 4. 最重要的未解决问题及已定位原因

### P1：原图14左上半栏OCR遗漏（根因已定位，尚未改代码）

- 原图第12题综合学习（两问）与第13题配对清晰存在，复原page2却整块空白。
- render Luna最后只读诊断：**原始全图Vision OCR在正确270°方向有103行，包含q12/q13；颜色过滤后的全图OCR只有59行，漏该块**。过滤后局部图仍可见黑色印刷，故不是源图残缺，也不是Word框裁切。
- 下一步：比较raw/filtered OCR行，按空间区域补回原始图/局部OCR漏读行，做位置去重并保留同源变换；不可硬编码文件名/题号或抄文本补结果。raw可能含手写，只能作为教师私有PREVIEW，最终学生路径仍隔离。
- 这一步**最后尚未修改提取代码、未重新渲染**。

### P1：原图15第20/21题及多处句尾不完整（尚待定位）

原图完整，根代理已看图。需比较raw/filtered canonical OCR文本与PDF实际文字/框宽，区分OCR缺尾和渲染截尾；尚未完成该对照。按上一问题方法精准补读，不能把“候选未锁定”当做内容遗漏的理由。

### P1：实际prepare失败已修代码，未重载复验

`workbench_files`只有既有kind，不能新增layout_preview。Luna已改为预览仅保存在TemplateFileStore，由snapshot记录asset ID/hash，并经教师/会话绑定预览接口取；不注册学生文件、不修改数据库CHECK。真实失败证据：`prepare-state.json`。

同次浏览器还发现后端FAILED但UI一直PREPARING：`useConversation.active/effect`原先没包含版式任务。已补layout/adaptation状态，开发侧测试通过；**修后真实浏览器未验证**。

### 仍需后续验收的边界

- 真实预览源顺序应13→14→15；UI可“应用建议页序”后保存，source hash保持。
- 相邻行字号仍明显不同，字体与原件完全一致尚未证明；报告有PREVIEW_RENDER_DRIFT，不可改FIT掩盖。
- 当前用户只确认按比例预览，**不要自行锁定A3/A4或测量尺寸**。最终打印等待用户规格。
- 三格式真实页面全链路和当前23题按区填入尚未完整验收；不能把合成测试当作本case通过。

## 5. 当前可直接看的材料与证据

- 实施计划：`docs/plans/2026-10-14-reference-layout-fidelity.md`
- 决策：`docs/decisions/DEV-034-reference-layout-fidelity.md`
- 任务：`DEV-11`；Bug：`progress/bugs/BUG-20261014-008.yaml`，仍OPEN。
- 主证据目录：`acceptance-runs/reference-layout-20261014/`
  - `handoff-state.json`、`prepare-state.json`、`01-prepare-registration-failed.jpg`（画面仍loading）
  - `layout-metadata.json`（有的报告使用page_candidates，不等于canonical.pages）、`previews/`、`derived-assets.txt`
  - `frontend-build.log`、`change-impact.md`、`checkpoint.md`
- 可见文字复原PDF/Word/PNG：`acceptance-runs/reference-layout-renderer-20261014/source-restore/`
  - `reference-source-restore.pdf`、`reference-source-restore.docx`、`page-1.png`到`page-3.png`
  - **这些仍是有缺失的私有参考预览，不能交付为合格学生卷。**
- 半字裁切修前：`source-restore-before-linefit/`
- 最初纯框debug：renderer证据根目录page-1/2/3.png，不能当复原通过证据。
- 原图本地只读副本：`/tmp/reference-layout-input/微信图片_20261012194746_13_214.jpg`、`..._14_214.jpg`、`..._15_214.jpg`。如果临时文件已消失，按当前会话原件URL/TemplateFileStore读回，不重新上传或重调模型。

## 6. 验证过什么，下一位不要重复什么

开发侧已做聚焦测试：提取4项、renderer/source DOCX/PDF缺字/content/admission/适配合计16项、候选校正/绑定/版式合同、最新schema kind与SSE状态等；前端构建通过。分批测试有重叠，**不要相加当独立总数**。

Astra独立验证通过的具体缺陷：CT_P段落替换不再AttributeError；LOCKED+preview恒PREVIEW/false；实际AX对预期AB正确报缺B；source_restore没有第二轮待填占位叠字；两项局部适配测试证明非目标子题/答案不改；三页垂直半字裁切已解除。Word resolver、hash定义、首页/偶页页眉与排除项、私有preview链路静态复核通过。

这不代表OCR完整、字体一致、最终打印或浏览器全链通过。只针对新修的P1与直接调用方复验，别全仓`unittest discover`或重跑已过的无关命题/预算测试。

相关测试可按需选：
`test_reference_layout_extract`、`test_reference_layout_renderer`、`test_reference_layout_pdf_check`、`test_reference_layout_docx_source`、`test_reference_layout_content`、`test_reference_layout_admission`、`test_workbench_layout_adaptation`、`test_workbench_layout_candidate_review`、`test_workbench_layout_schema_contract`、`test_workbench_reference_layout_contract`。所有运行使用项目`.venv/bin/python`；先看测试是否注入fake/隔离，不能偷偷调用真实模型。

## 7. 建议接手顺序

1. 读AGENTS/本文/计划，核对相关Git状态和运行任务。保留全部未提交现场。
2. 用Luna精准修raw与filtered OCR覆盖合并，查15图句尾；保存失败样本与修后新产物。由Astra对照三张原图验收，不接受纯框、半字或空半栏。
3. 按需重启API/worker/scheduler加载已修kind登记和SSE代码；无需PG/MQ/前端重启。
4. 用真实Chrome在当前会话点“重试本地提取”（先刷新读取FAILED），产生新本地job。不要手工改失败任务为成功；不要触发题目重生成。
5. 核对自动进度终态、建议页序保存、三张原图与模板同页对照、刷新后状态；确认输出PREVIEW且未校准提示。桌面及390px各一次，收集必要截图/网络和控制台结果。
6. 按计划完成尚缺代表性Word/文字PDF/扫描PDF与溢出正反例。只补缺失证据，已过项不重复。当前原图最终纸型仍由用户后续确认。
7. 更新BUG008/DEV11、Notion回读（本轮尚未同步Bug008）、交接及`project_memory.py finish --task DEV-11`。新Bug search应在创建最终handoff之前做，否则base_session门禁会报早于检查点；不要改指纹伪造通过。

## 8. 安全重启要点

使用`tools.local_runtime_processes._read_pid_file/verify_pid_ownership`确认主进程归属；确认无QUEUED/RUNNING和未投递outbox，再仅SIGTERM主scheduler/worker，等待退出（不强杀）。保留两条历史RECONCILING。

API使用`launchctl remove com.zhijuan.local.api`后，**同时等label消失且8000端口无人监听**，再执行：

```sh
launchctl submit -l com.zhijuan.local.api -- /Users/fangzengxing/zhijuan_spec_v1_4/tools/start-local.zsh --serve-api
.venv/bin/python tools/local_runtime.py start-generation
```

若remove尚在异步清理时submit，label可能再次被移除，导致前端代理500；上轮曾发生，勿重复。实际按钮前GET `/readyz`确认READY。不要把配置或.env打印出来。

## 9. 浏览器与子代理

浏览器操作统一用`mcp__cua_repl.js`，不得shell Playwright/AppleScript绕开。新接手先读工具文档/按首调用要求绑定上面Chrome URL；跨压缩会话先`cua.rewriteDocumentation()`。旧Chrome tab id1595130688可能仍存在，以live inventory为准。用户当前会话曾停在prepare loading；后端真实已FAILED，刷新后应显示失败/重试。

旧子代理均已请求停止，不依赖其仍可继续。最后render Luna已回复停止且无额外提取修改；extract pending_init已中断。新agent可新建Luna子代理开发、Astra主验收。工具曾出现agent thread limit，若旧代理不能恢复，重新分配已有可用Luna并明确文件所有权，别等待无响应代理。
