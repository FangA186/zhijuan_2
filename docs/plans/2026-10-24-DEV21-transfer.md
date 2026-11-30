# DEV-21 六组原版式出卷：停止开发交接

更新时间：2026-10-24。用户要求交给其他人继续，本次只整理交接，不再发起模型调用。

## 结论与真实交付状态

**未完成。六组材料没有一组完成本轮最终学生 Word/PDF、逐页视觉、真实网页预览下载的完整验收。不能声称 95% 成功率。**

当前不是单纯 JSON 语法问题：结构解析已有保存结果，阻塞集中在原版式题区覆盖、复合图映射、新题内容适配原有块结构、扫描 PDF 重建及上游不完整返回。

当前任务 DEV-21，保持 IN_PROGRESS。早期 DEV-17 的单份卷已在账本标 DONE，不代表这六组通过；旧 slot_015、44/45 的交接不能当作当前六组起点。上一份交接 `progress/handoffs/DEV-21--20261024-schema-stage-checkpoint.yaml` 的部分 UNKNOWN 状态已过期，以本文和新只读快照为准。

## 必须遵守的边界

- 读取根 AGENTS.md、相关子目录 AGENTS、progress/current.md；修改前核对 Git 状态。工作区已有大量其他历史修改，不可覆盖、清理、提交、推送。
- 保留成功结构、蓝图、已生成题目；从具体失败阶段续做，不重跑整单。不要用仅一个样本替代六组回归。
- 原版式学生卷，禁止用规范排版替代，禁止输出教师答案；公开输出不展示私有推理。
- 用户已授权后续必要模型调用，但旧 UNKNOWN 运行/费用必须保留，先检查具体运行状态。不得直接重放原 run 或因为费用未知就当作没发生。
- 不放宽题区、图片、源内容、质量、权限校验换绿灯。新 source-proof 规则仍需负例和实际产物验证。
- 当前未使用子代理；无用户明确授权不要主动派生。
- 用户要求持续查看额度，低于 5% 剩余写完整交接；本次最近额度查询剩余 44%，不是剩余 token 估算。

## 六组定位与现场

原文件名/SHA、当前 session 与 source_session：`acceptance-runs/dev21-six-paper-frozen-20261024/scoped-matrix.json`。
本次交接重新读取了 DB：`acceptance-runs/dev21-six-paper-repair-20261024/handoff-live-state.json`。该文件分别保存 session.task 与 repository_job；**云南/道法 session 快照还显示 QUEUED，但真实 job 分别 COMPLETED/FAILED，不可按快照重复发送。** 此状态投影差异需要继续修复。

|组|当前会话|实际状态及下一步|
|---|---|---|
|地理 DOCX|3b086e6a-517f-5f57-b2c1-39454ba2e1bf|结构 v2、原生版式已保存；生成 job cce23af4-b23e-4791-82e1-b72b27718247 为 RECONCILING，7/16 组（21/60 小题）已保存。只续剩余组。|
|九年级数学 DOCX|0a541003-528a-5507-ac83-2b9c2d27ffdc|结构 v2、原蓝图保留；本地重校验 job 44139015-bd50-4809-8f16-6a882b367fa6 已 COMPLETED，原生版式已保存、max_calls=0。尚未进入本轮整卷生成验收。|
|一年级语文 A3 DOCX|f3f83dce-915c-50e5-962d-b1e67967f48b|结构 v1 保存；绑定 job 80e213a1-960c-4da5-91c9-86448da290d6 FAILED/HERMES_NATIVE_BINDING_FAILED。旧上游已经明确 failed，费用仍 UNKNOWN。可按已有独立绑定重试流程启动新尝试，保留旧记录。|
|八年级数学 DOCX|58d36821-a0ea-5905-8fe1-fcd7afef55eb|本轮解析 job ef7a451f-58d0-45b4-b4af-6355c386dc19 FAILED/HERMES_PROVIDER_TERMINAL_FAILED，没有本轮结构。旧 source_session 2caa7e20-2390-566b-a36f-91e718a6bc4e 有成功结构，应核对相同原件 SHA 后从那里继续，不能重新解析整单。|
|云南扫描 PDF|4b2e0aa7-7229-5295-8274-9a63b08f084a|结构 v2、规划 job c0a3d8aa-1155-43d6-a57e-2e1a175d79a2 实际 COMPLETED。原 PDF 8 页；本地 OCR 候选已提取，可信题区绑定和原版式重建未完成。|
|道法 PDF+2图|44333bf6-5baa-594d-a8c8-5085b6c2edc7|结构 v2 保存；规划 job c94368a7-2beb-40dd-844a-b073add47faa 实际 FAILED；run_05c1516c0edf48a6a133998368647be6。需保留结构、单独修复规划和 PDF 版式。|

前四份 DOCX 位于仓库根目录。云南 PDF 原路径：
`/Users/fangzengxing/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_4e4cxl3o2r5322_e311/temp/RWTemp/2026-10/e307b4c3c96179435f1b68208a4673a5/2026年云南初中学业水平考试试卷.pdf`。
道法材料通过原会话/source bundle 找，不要求用户重传；不要把云南文件冒充道法失败材料。

## 已修改的主要模块（不等于业务验收通过）

### 1. Schema 与执行/费用状态

- `tools/strict_schema_compile.py`、`strict_schema_conditions.py`、`scoped_output_schema.py`：同源编译、实际请求作用域；上一阶段六 parser 调用 scoped=true 已有证据。
- 新 `tools/native_student_schema.py`，配合 `services/exam/student_generation.py`、`services/hermes_adapter/run_request.py`、final_payload：把原版式块数量/类型/字数、固定题型/ID/分值、选项数量、图形尺寸与面板数限制送到实际 student_author Schema；后端继续完整校验。
- `tools/live_budget_{stream,responses,receipts,stream_receipts,ledger,proxy}.py`、`services/hermes_adapter/budget_receipt.py`：明确 response.failed/incomplete 与真正缺 terminal 分离；新增 append-only provider_terminal_observations，不改旧 reservation 的 UNKNOWN/费用。
- planner 输出预算由旧 4096 提升为 65536；planner/student_author 增加精确 Run-Ref 关联。不是降低校验，也不保证上游不超时。
- `http_runner.py`、`services/api/job_run_events.py` 加入 admitted deadline_utc，方便定位真实执行超时。

旧 1187/1192 proxy receipt 的安全结构日志明确 response.failed；已做精确 task/run 对应并追加执行观察，旧费用字段未改。旧 1200 不具备可靠 run 绑定，**不能靠时间猜归属**。证据 `imported-terminal-evidence.json`、`execution-reconciliation.json`。不要把 Hermes 的“98 秒可能超时”推断写成确认事实。

### 2. DOCX 原生题区与复合选项图

- `native_option_tables.py`：有限、源文本确证的 A–D 选项排列表格；不把任意数据表当选项。
- `native_exam_prelude.py`、`native_prelude_facts/public.py`、`native_source_scaffolding.py`：空段、标题/考试说明等系统结构处理，非空题干不能任意补造或删除。
- `native_virtual_groups.py`、`native_parent_material.py`、`native_material_order.py`：来源可证明的范围父题、复合题共用材料及图的位置，禁止跨下一道主问题。
- `native_image_groups.py`、`native_option_atlas.py`、`native_option_glyphs.py`、`native_option_atlas_binding.py`：保留原 Word 单张图片/单个框，把源图中真实 A–D 关联到四个新选项。
- `native_option_group_render.py`、`native_option_caption.py`、native_render/requirements/display_frames/private_image_geometry 等：新资产合成到原框，不能直接复用原题图像作为新题。
- 三个 native/template schema 的 image selector 支持严格四选项数组，消费者已同步展开。
- 物理切图曾导致 PDF 1–4 个墨迹像素差异，严格等价验证拒绝，**没有采用**；实验留在 `acceptance-runs/.../experiments/`。不得把 math9-atlas-variant 的局部 PASS 当整卷通过。

### 3. 无模型本地重校验

`native_local_revalidation.py`、native_binding_service/jobs/worker/routes：必须同会话、同原件 SHA、同来源修订和结构身份，使用已有完整且费用/来源确证的候选重新编译；不覆盖已有原生记录。

API：`POST /v1/workbench/sessions/{sid}/native-binding`，If-Match 当前版本、独立 Idempotency-Key，body `{authorize_model:false,revalidate_job_id:旧候选job}`。已经成功的不要再发。

- 地理旧候选 50e0f780-f1a8-4778-8088-2fb0401dfec3 → 本地 job 0db620b2-d5ea-4b83-b7d6-c9e4c7170ecd COMPLETED。
- 九数旧候选 3987c095-7d75-454f-9e6d-5d5c8d91903f → 本地 job 44139015-bd50-4809-8f16-6a882b367fa6 COMPLETED。本次 fresh DB 证实 native_saved=true，结构 hash 与重校验前相同。

### 4. PDF 尚未打通的部分

`services/reference_layout/pdf_ocr.py`、extract/pdf_bbox/assemble：仅无文本页使用本地 Poppler+Vision OCR，保留 physical page 坐标，editable=false、review_required，不能自动锁定。`yunnan-ocr-candidate.json` 为实际 8 页 OCR 候选，不是生成试卷。

reference_layout_worker 与 `workbench_layout_routes.py` 修复旧未锁定候选缓存命中，版本 reference-layout-ocr-v2。**先前 pdf-refresh-admissions.json 的 200 实际命中旧缓存，没有新刷新；路由修复后尚未做真实刷新确认。**

后续必须补可信题区合并/绑定、选择题排布、图形和多部分材料，审阅后锁定再输出。已有 reference_layout_content/_renderer/_docx 和 layout_candidate_review/assert_lockable 是入口；OCR 提取不等于这些功能已实现。

## 地理续做的精确上下文

- plan_id 51ca4510-c681-409b-9708-4d264cb663bf，plan_hash b456529a5236e301ca4ac3421de2610d3d538f6127a485949706b081bab319e5。
- 已保存 21 题，绝不能重生成覆盖。证据 geo-preservation-check.json、geo-remaining-v1.json。
- slot008 原 author run_13aaa7ac7f734084a27fa2a966422f80：超过原生 50 字限制（53字）。修复 run_cb2030bae21e4dfcba64532ec740a6b4 后原生 cancelled，旧 receipt1210 UNKNOWN。
- 已执行一次显式“仅剩余组”替换；resume1 author run_6eb042a2baa64e8797d4f23570d8fa37 完整但额外段落/表格被拒绝。
- resume1 repair run_29e732a48ca540289bd5ca70bd6677ef，receipt1212 UNKNOWN，原生 failed 且未收到完整 terminal。没有采用其输出。
- 新 native_student_schema 在这些失败之后才完成部署，尚未进行新的生成验证。
- 下一步先只读检查原生 run 状态，确认没有活跃执行；使用已有 retry-failed-generation 的显式替换入口、新幂等键、保留旧审计/费用，只继续未完成组。不要直接重放 run，也不要手改 job 成功。检查既有接口的 abandon_unknown_result/authorize_new_call 语义及用户授权记录。

## 运行环境与部署注意

- API 8000、Web 3002；launchd com.zhijuan.local.api / worker / scheduler。
- 原创 Hermes 8644，parser 8645；不操作无关 dev08 容器。
- 当前实际 model 是 gpt-6.1-sol，经 GPT Responses 中转，**不是 DeepSeek 官方生产链路**。DeepSeek 迁移/兼容没有完成实测，不能承诺换模型直接可用。
- 当前预算代理容器 zhijuan-workflow-20260922-live-budget-proxy-1，id b10eff320b4b44eb0500dc6d147d23322e1ff42d7ec295d3791beb6f060aaa27；部署证据 proxy-native-student-deployment.json。
- 旧代理保留为 ...-before-native-student-contract-20261024。不要盲目再次运行 deploy_student_proxy.py；不要删容器、ledger 或费用。
- ledger `/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite`。只输出安全列，不读取/打印密钥或原始模型思考。
- API SIGTERM 曾因 SSE 不退出；重启前检查活动请求/作业，不能杀掉模型任务。最新 API/worker 已重启过，接手仍应验证模块加载和 health。
- 项目 Python `.venv/bin/python`，先 import services.api.settings 加载配置；HTTP 本地请求用 trust_env=False。
- 原生候选/运行检查用 existing repositories/adapter；不要直接批量改数据库状态。

## 测试与未验证的界限

本轮证据目录：`acceptance-runs/dev21-six-paper-repair-20261024/`。

- full-targeted-tests.log：84 passed、13 subtests（当时版本）；包含原生渲染/语义/材料顺序/恢复/终态等。后续还有小范围修改，不能宣称此日志覆盖最终全部代码。
- output-contract-tests.log：10 passed、7 subtests；另有 native_student_schema、scanned_pdf_candidates、local_revalidation、source_proofs 测试。
- 最近 200 行检查通过；本轮没有完成最终全面集成测试。
- 实际 IAB 点击过地理“复用原蓝图，按原版式继续生成”，有真实生成；九数本地重校验真实后台已通过。
- 六卷最终预览、下载、逐页视觉均未完成；旧报告/旧产物不作为本轮验收。
- 报告中的 REVEW_REQUIRED/DRAFT_ONLY_READY 不是题目质量通过，更不是教师签收。

## 接手建议顺序

1. 读本文和 handoff-live-state.json，重新确认 DB job 与 session/UI 状态，修复上述过期投影，避免把规划成功/失败显示为排队。
2. 九数原版式已经实际保存，直接从原蓝图进入生成；先用真实输出检验复合选项 compositor 与布局。
3. 地理核对已停上游后，仅续剩余组，验证刚部署的 student strict Schema 是否真正限制实际 wire 输出。
4. 一年级语文仅修绑定；八数复用旧会话已成功结构，核对原件 SHA 与来源，保留所有失败审计。
5. PDF 两组继续独立规划/版式步骤，先确认缓存刷新真实生效，再实现可信题区和渲染，不跳过审阅门禁。
6. 每组输出学生 Word/PDF 后逐页比对原件，核对题图/标签、题区、表格、分页、字体/缺字、空白、内容边界；用真实网页预览/下载，记录桌面和窄屏、刷新、网络、控制台。
7. 分别统计首轮解析、生成、可用成卷成功率；六组修复通过也不能证明任意试卷 95%。

## 记录欠账与责任说明

当前主要开放 Bug：BUG-20261024-005。相关 BUG-20261024-002/003/004、BUG-20261021-003 见 progress/bugs。上一阶段已同步 Notion 并回读，但**本轮新增修复还没有补齐 Bug 事件、决策/影响记录、Notion 同步和回读、finish 门禁**。不要把之前的 finish PASS 当成本轮完成。本交接明确保留这些欠账，没有伪造完成状态。

Notion Bug005： https://app.notion.com/p/402a7a41f60a81a7a491dc9313bba70f?pvs=204
数据源 f3c8bff7-9608-47a4-8a3c-6084d22e8677；同步入口 tools/bug_memory.py notion-export / mark-synced（先读 --help），progress/bugs/notion-sync.json。

我的主要不足：扩展了很多局部兼容修复，但未及时收敛到一份完整成卷再扩大回归；把局部检查进展讲得过多，最终交付仍未完成。接手应以真实文件和页面验收推进，不能以继续增加局部检查代替交付。
