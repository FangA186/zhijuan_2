> **2026-10-22 后续状态已更新：45/45小问完成。最新继续入口为 [DEV17-final-continuation](2026-10-22-DEV17-final-continuation.md)；本文件44/45及预算14%为历史检查点，不能沿用。**

# DEV-17 换窗口交接：原版式化学学生卷与实时进度

> 本文件是最新接手入口，覆盖旧交接中“尚未绑定/逐题生成中/尚未实现图形排版”等过期状态。
> 本轮按用户要求停止实施并整理交接，没有新发模型调用、重启服务或提交 Git。

## 目标与授权

- 用户要在真实教师网页走完上传参考卷、教材/省市选择、确认要求、原版式生成、预览、Word/PDF 下载。
- 必须复刻原版式；用户明确拒绝“规范排版”替代。六页机械通过也不等于版式视觉通过。
- 当前仅学生卷，不生成答案、盲解或发布；保持公开投影、来源哈希、版本与预算门禁。
- 用户明确授权后续修复计费，并在未知结果可能重复费用的提问后答复“我允许你无限次数的调用”。这是新修复调用授权，不允许伪造旧 UNKNOWN 费用或重放旧 run。
- 新增要求：显示“已完成第XX题：题干片段…”、展开完整内容和真实流式公开输出。不得展示模型私有推理链；只展示公开文本、阶段、实际用时。
- 不提交/推送/重置/清理 Git；共享 main 极脏，保留他人改动。单个自有代码文件最多200行。没有要求启用新子代理。
- 账号额度本次实时核对 usedPercent=86，剩余14%。后续持续检查，低于5%写完整进度、目标、剩余步骤再停。

## 现场身份

- 仓库：`/Users/fangzengxing/zhijuan_spec_v1_4`；HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`。
- 工作项：DEV-17，IN_PROGRESS；Bug：BUG-20261021-010，OPEN，不能关闭。
- 教师页面：`http://127.0.0.1:3002/?session=0bda5b49-128a-58fc-ae63-612936d9509e`。
- 原件：`/Users/fangzengxing/Desktop/九年化学素养（二）——问卷.docx`。
- 原件SHA256：`5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de`，原件未修改。
- 归一化资产冻结SHA：`d1e546fee7ccd2b0ca665a6a61cddddc81bd05c153b18a72123df530a16852b9`；旧7afa开头值已过期。
- 原蓝图：`4048569b-4beb-4efb-9d7e-24061240d502`，COMPLETED，哈希`1a5fdc342e3da3b51b4f23e62c6491731da541a09a21c54287584001e207d3ee`。
- 学生生成job：`83f88d68-6d52-4852-a499-4bf6285f7bd7`；42顶层槽、45小问。化学九年级人教上册、江西上饶、整本书、100分60分钟。

## 本次重新读取数据库得到的状态

- job `PARTIAL_FAILED`，44/45完成，97%；session version=31。
- 唯一非完成槽：`slot_015`（页面第15题），FAIL，repair_attempt=2，failure_code=GENERATION_ERROR。
- 预算账本只读汇总：SUCCEEDED1112、UNKNOWN27、TRUNCATED_OUTPUT2、INVALID_OUTPUT1、NOT_DISPATCHED1；**RESERVED为0**。这些是全账本汇总，不能当本题费用或调用数。
- 旧 UNKNOWN 全保留；绝不能清账或把 unknown 当零费失败。
- 工作流阶段本轮未独立确认（session顶层workflow无值），不要据空值推断成功。
- 旧成卷曾READY且下载成功；定向修题后文件已标STALE，最终必须重建再验收。当前新文件状态需下一窗口重新读取。

## 已完成的真实链路（不是最终验收）

1. 原DOCX旧公式/WMF归一化、文本框Choice/Fallback镜像、旋转学生信息栏、40图片occurrence无损联系表等已接线。私有原图不作为新题公共资产输出。
2. 第三次真实原生绑定通过：job `085b0bce-16e3-48ee-9e4d-274f4686be9c`，run `run_358a7a04a68d4c71a4d026a6c086e374`。原件/spec/原蓝图保留。
3. 从教师网页“复用原蓝图，按原版式继续生成”进入真实学生job，曾完成45/45。
4. 严格公共组件闭包发现q3/q27多余段落，页面定向修复slot_003、slot_024成功；旧revision归档，其他40顶层槽/43小问hash保持。
5. PDF门禁曾误计已受信验证的镜像文本框两次，已仅对严格镜像去重；真实缺字/普通重复仍失败。
6. 从网页“仅重新生成文件”纯本地成卷成功：6页机械PDF PASS，Word/PDF READY，模型run_refs/结果/账本数量不变。
7. 实际浏览器打开PDF并翻至第2页、打开Word预览，实际下载`/Users/fangzengxing/Downloads/学生试卷 (2).pdf`和`学生试卷 (3).docx`。
8. 随后视觉发现q11白底图遮挡题干、内嵌公式字号过小、q9C原有选项前缀丢失，以及图片页归属/流式位置漂移。**所以最终原版式验收未通过。**
9. 已实现透明底、图框内完整文字排版≥6pt、物理可读性检查、q9C源证实前缀恢复。39图离线探针31通过/8失败，归于5题。
10. 从教师网页“仅修复这5题”真实启动q13/15/19/42/44，槽为slot_013/015/019/039/041；四题成功，仅q15失败，当前44/45。

## 最新改动：代码已落盘但未部署

- `services/hermes_adapter/run_request.py`、`tools/live_budget_responses.py`：仅student_author推理effort从xhigh调到high，模型仍gpt-6.1-sol，其他角色仍xhigh；严格检查不变。代理也强制effort，故必须重载预算代理才能生效。没有在当前运行时验证新配置。
- `services/workbench/generation_replacement.py`：按当前resume代识别实际run；PAUSED支持精确终态核对。已有候选只在归档、FAIL、revision标记/hash匹配且有native_shape_repairs授权时允许续写，不覆盖好题。
- `services/exam/student_native_readability.py`：具体图形kind/family不符反馈，避免把错误图形误报成笼统缺JSON。
- q15本轮真实失败：先图标签重叠；一次模型返回counting_rods SVG而冻结要求科学图，被正确拒绝；最后一次输出schema非法。需要保留要求重新生成正确科学图，不是改renderer跳过。
- q15图框约95.25×76.323pt；保持冻结family、比例、分值和组件数量，简化密集标签但不可删语义。
- `UnknownGenerationReplacement.tsx`：已有具体版式定向修复时隐藏泛用替代按钮，避免重复操作。
- 最新23项隔离单测通过；**这些最新改动后前端build尚未重跑、服务尚未重载、浏览器尚未验证。**

## 实时进度UI完成范围

- `apps/web/src/pages/conversation/GenerationLiveFeed.tsx`置于最新对话底部左侧，最近6题/展开全部/单题展开，题号+省略题干；失败独立，不计完成。
- `services/workbench/generation_display.py`、`public_text_stream.py`只提取当前精确作者run、public.prompt/options/children中已闭合文本，不输出原始JSON、工具参数、reasoning/private。
- SSE沿用真实快照通知、实际用时；上游若缓存不出增量就真实显示等待，不能模拟打字或宣称私有思考流。
- 实际浏览器桌面1280×900无横向溢出；默认498px已有截图。**390px尚未验收；持续非空token流尚未现场观察到。**
- 上个窗口CUA dev17Tab=browser3/tab7，dev17Viewport临时1280×900；下一窗口先rewriteDocumentation/getState，不依赖旧变量。完成时务必viewport.reset()。

## 关键模块入口

- 原生绑定：`services/workbench/native_binding_runtime.py`及同名前缀compile/jobs/worker/service/retry/projection模块。
- 定向修复：`generation_shape_targets.py`、`generation_shape_repair.py`、`services/api/native_result_revision.py`；旧结果append-only归档、新版CAS保存。
- `services/worker/jobs.py`：新题上下文排除pending revision旧候选，传受信修复反馈。
- 图形：`services/reference_layout/native_graphic_renderer.py`、`native_graphic_text.py`、`native_graphic_geometry.py`、`native_display_frames.py`；呈现版本native-public-figure-typesetting.v1，最小6pt。
- 原生嵌图：`services/workbench/native_figure_layout.py`、`native_generated.py`、`services/reference_layout/native_render.py`，Word图框位置尺寸不改，完整文字/墨迹不可丢。
- 不能改存量公共PNG renderer来改变旧asset_id再现hash；只做受信原生呈现变换。
- 严格组件：`native_public_shapes.py`、`student_generation_checks.py`（checker_version3），图组件/段落/选项不可多或少。
- 本地文件重建：`native_file_retry.py`、`NativeFileRetryAction.tsx`、`upload_repository.py`允许同任务文件STALE→READY。
- API路由：`services/api/routes/workbench_structure_repair_routes.py`，含repair-native-generated-shape、retry-native-files、显式替代。

## 下一窗口执行顺序

1. 读AGENTS、progress/current.md、本文件及DEV17任务；对相关改动Git核对，Bug记忆检索。不要重新规划/重跑全部45题。
2. 紧凑重读job/失败槽、活跃任务、outbox及预算预留；本文件快照不代替实时检查。仅安全空窗部署上述author high与最新恢复/诊断改动。
3. 重载API/worker/scheduler和预算代理；不要动数据库历史。API8000、web3002、author8644、parser8645、budget8650。
4. 教师页面新鲜读取，点击“仅修复这1题”，只修slot_015，旧44题保留。现有计费授权足够，无需重复问许可。先确认旧尝试终态，unknown只对账/显式新attempt。
5. 45/45后从实际流程生成原版式Word/PDF；失败只处理当前门禁，不删安全用例。必要时纯本地“仅重新生成文件”，不重新调用模型。
6. 取最终新文件，渲染全部六页并逐页核对：q11遮挡、q12公式字号、q9C、五修复题、原版式和页归属。之前6页PASS是旧文件，不能沿用。
7. 实际浏览器桌面/390px、刷新、控制台、按钮禁用原因、PDF翻页/Word预览/下载哈希；恢复viewport。检查学生产物无答案。
8. 记录真实证据；更新Bug010、影响/决策、任务卡和新交接，Notion原卡更新并fetch回读/同步指纹；生成current，运行finish DEV-17。完成前保持OPEN/IN_PROGRESS。

## 环境和安全重载

- `.venv/bin/python`；访问DB先import services.api.settings.settings；本机HTTP使用trust_env=False。
- launchd：com.zhijuan.local.api、com.zhijuan.local.worker、com.zhijuan.local.scheduler；web为com.zhijuan.dev08.web。
- worker threads/concurrency1。预算容器zhijuan-workflow-20260922-live-budget-proxy-1。
- 账本`/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite`；只读查状态，禁止清理UNKNOWN。
- 账号额度工具get_usage_limits的remaining=100-usedPercent。API/worker日志.runtime/logs/api.log、worker.log。

## 证据与测试

证据根：`acceptance-runs/dev17-chemistry-native-web-20261022/`。

- student-high-profile-tests-final.log：本次读取确认23 PASS。上一轮失败日志保留。
- physical-figure-final-tests.log 14PASS；native-figure-tests.log 26PASS；native-exact-final-tests.log 39PASS；native-closure-integration-tests-final.log 16PASS；final-file-gate-tests.log 22PASS（历史节点范围，不能代替最终新文件）。
- native-figure-typesetting-probe.json：39图31PASS/8FAIL；pre-physical-figure-repair.json有42槽hash与目标5题。
- completed-file-retry-verification.json：旧成卷机械PASS、6页、无新计费。
- page-live-feed-bottom.png、page-live-wide1280.png、page-pdf-preview.png；page-live-feed.png为旧失败位置截图，保留。
- first-学生试卷.pdf/.docx、学生试卷.pdf/.docx、final-page-images/page-1..6.png均是首次成卷视觉问题证据，**不是当前最终版**。
- 继续适当检查：`python -m unittest tests.test_student_generation_replacement tests.test_native_figure_typesetting tests.test_live_budget_responses_contract tests.test_gpt_business_run_contract`；前端npm run build；tools/check_code_lines.py。
- 不跑未经核对的全量discover/all-offline（部分会加载.env计费）。

## 记录欠账

- 旧`docs/plans/2026-10-22-chemistry-native-web-handoff.md`保留历史检查点；本文件为最新。
- `progress/handoffs/DEV-17--real-student-generation-20261022.yaml`、work.yaml最新描述、Bug010和Notion均落后于44/45阶段，不能当现状。
- Notion原卡：https://app.notion.com/p/400a7a41f60a81e0aab1ecb23fdc4d03 ，待处理；最后同步指纹c80c3cde3068495241a54f5a483982192279dd7dcb61c32104cad343eb4eb00d。
- Notion尚缺exact closure、PDF去重、真实下载、视觉失败、图形排版和最新44/45；不得写原题正文/私有图片/私有推理/密钥。
- `docs/decisions/2026-10-22-explicit-student-attempt-replacement.md`需补物理字号/呈现和author high变更，明确覆盖旧xhigh决定；接口/安全检查未放宽。
- DEV17 extra-tasks范围需核对纳入worker/jobs.py、api/native_result_revision.py、hermes_adapter/run_request.py、tools/live_budget_responses.py。
- 没有运行新finish来假装完成，没有提交/推送。最终目标仍未完成，剩余核心是第15题及最终原版式视觉与页面验收。
