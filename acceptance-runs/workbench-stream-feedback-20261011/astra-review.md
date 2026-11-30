# Astra 独立验收：结构解析终态、可信用量和实时反馈

日期：2026-10-12（Asia/Shanghai）  
任务：DEV-09，本轮 v8 截断 JSON 与静态 0% 反馈。  
最终结论：**PASS，覆盖本轮本地 Responses 终态/可信用量处理、实时反馈链路、已实测桌面和窄屏展示，以及用户随后明确批准的一次五图真实结构解析。** 初次复核的两项直接缺口已修复、部署并完成第二次限定复核；追加的唯一真实解析也已成功。下文保留先前失败和无付费验证阶段的事实；不保证外部中转以后不再断流，不签署完整出卷或学科正确性。

## 范围及证据层级

- 独立读取 Responses 代理、固定 Hermes overlay、共享预算回执、结构 runtime/worker/feedback、对账、API snapshot/SSE、反馈组件与直接调用方。
- 父代理诊断采用 diagnostic.json 和 historical-correction.json；独立验收者未读取原始上传文件、完整模型输出、私有推理、密钥文件、.runtime、Docker Env 或数据库，也未执行模型调用、重传、生成或业务写入。用户后续批准的一次真实解析由父代理执行，补验采用其安全运行证据和独立 API GET。
- 开发报告的 20 项后端 fake、7 项前端针对性检查及构建不重复运行。针对本轮发现的具体风险只运行两个纯 fake 复现，均无数据库和网络。
- UI 通过 CUA 原生 Chrome App 操作与 AX/截图核对；没有使用被 request-header policy 阻断的 tab 接口或其他浏览器自动化技术。先切到空白模板，再核对页面，报告不保存原卷正文。

## 初次发现的直接缺口（最终均已关闭）

### STREAM-REVIEW-01 / P1：结构 parser 未实际订阅原生 SSE

`structure_runtime.py` 使用 capability_grant_ref=`isolated-local-template-parser-no-tools`，但 `http_runner.py:107` 的 RunStream.start 白名单只有 `isolated-local-generation` 与 `isolated-local-template-search`。因此新增 StructureFeedback.activity 在真实结构解析路径上收不到 message.delta。

独立 fake 调用实际 HermesHttpAdapter，使用当前 structure parser 的 provider/model/role/capability 和 httpx.MockTransport：发生一次 POST admission、一次 GET state，但 RunStream.start 调用次数为 0。当前页面的 18265 字符由历史 metadata 修正提供，不能代替未来实时订阅证据。

最小修复：显式允许该受信结构 parser capability 订阅只读原生事件；回归需经过实际 adapter→RunStream.start，而不是仅由 fake runtime 手动 emit delta。保持 public_event 的 reasoning 拒绝及 StructureFeedback 的 task/run 绑定。

### STREAM-REVIEW-02 / P2：同一 receipt 多次对账重复累计 usage

`services/template_documents/reconciliation.py:34` 的 _record_usage 对每次可信 usage 直接 append；新共享助手在 UNKNOWN receipt 含真实 usage 时也返回该用量。worker 首次登记后或同一 run 多次 GET 对账，会再次累计同一调用。

独立零数据库 fake 向同一 job 连续登记同一份 7 input + 4 output = 11 tokens 的可信回执，得到 2 条 usage_runs，合计 22 tokens。GET 对账不能被记录成新增模型调用。最小修复应绑定同一 task/run/receipt 更新或去重，并保留真实 usage、未知状态及其他既有历史用量。

## 第二次限定复核与关闭依据

### STREAM-REVIEW-01：CLOSED / PASS

最终重新读取 `services/hermes_adapter/http_runner.py`，新增订阅条件同时要求 role=`template_structure_parser` 和 capability_grant_ref=`isolated-local-template-parser-no-tools`。符合条件的真实 adapter 路径在 admission 后执行 RunStream.start；没有扩大到其他角色/任意 capability，没有增加工具授权，也没有新增模型 POST。

独立读取新增 `tests/test_hermes_structure_runstream.py`：测试经过真实 HermesHttpAdapter→execute_stage→RunStream.start→httpx.MockTransport 的 `/events` GET，把收到的 message.delta 交给 StructureFeedback.activity，并在末次 flush 保存精确字符数；断言反馈保存内容不含 delta 正文。相比初次 fake runtime 手动 emit，此测试覆盖了原来遗漏的订阅入口。该项由 Luna 运行通过，本次复核未重复执行。

原 `public_event` 的 reasoning 事件拒绝和 StructureFeedback.activity 的精确 task_ref/run_id 检查保持；只计公开 message.delta 长度，run.result 全文和私有 reasoning 不进入反馈存储。

### STREAM-REVIEW-02：CLOSED / PASS

最终重新读取共享 receipt helper，其在 task_ref/role/model 绑定通过后，把稳定 task_ref 附加到可信 usage。新增 `services/template_documents/usage_receipts.py` 仅接受 budget_proxy 来源且带 task_ref 的记录，若 usage_runs 已存在相同 source/task_ref 则不追加；不同 task_ref 即使 token 数相同也保留独立记录。reconciliation._record_usage 作为兼容入口调用此助手，首次 worker 保存的 usage 同样携带该稳定标识。

独立读取新增 `tests/test_template_usage_receipt_dedupe.py`：从 worker 已保存的 11 tokens 记录开始，连续两次对账仍只有一条；另一个 task_ref 使用相同数值时保留第二条。该项由 Luna 运行通过，本次复核未重复执行；未改写旧历史用量。

### 最终部署证据

`runtime.json` 已追加最终应用重启时间 `2026-10-11T16:21:24.578074Z`、final_api_ready=true、stream_subscription_fix_loaded=true、usage_receipt_deduplication_fix_loaded=true。API/worker/scheduler 最终重启与加载状态采用父代理受限部署回读证据。两项修复不改变 Hermes 镜像；前次独立读取的三个 terminal-required 容器证据仍适用。

第二次复核没有重跑旧 20 项协议 fake、前端测试或浏览器，没有新的模型、上传、数据库或生成操作；此前桌面及 375×667 的实际展示验收保持有效。

## 已符合的协议与安全行为

- 代理刷新 EOF 最后一帧；真实 completed 后的 DONE 正常结束，没有真实终态仍记 UNKNOWN，缺 usage 不伪造 0。
- overlay 对原 commit 和源文件 SHA 严格预检，仅在项目 no-replay Responses profile 要求实际终态。consumer、Relay finalizer 和最终返回均覆盖，不能用有部分输出的 EOF 合成 completed；已保留物理和外层重发禁用。
- 独立读取三角色容器公开源码和唯一非秘密开关：实际镜像均为 `sha256:43654d26d7270c94812946e94ffc97256171fd55ae84b1ce1a3513327e564b37`，UID 10001 可读；提取策略函数执行结果均为 retry_limit=0、require_terminal=true、flag=1。codex_runtime.py SHA 均为 `4a420063f91558e49394a87522456dd31b7da4624b9ea642eac799894937faee`，与 runtime.json 一致。
- 共享 receipt helper 按 task_ref/role/model 精确绑定；UNKNOWN/RESERVED 优先于 native 伪完成或 JSON 错误，已有可信非零 usage 保留。缺可信 usage 时清除 native 全零，不将其称为已知用量；RESERVED 有界重查均为 GET。
- 结构反馈只存固定中文阶段、时间、页数、字符计数和校验后的结构计数。reasoning.available 不在 public_event 白名单；activity 只计 message.delta 长度，并检查 task_ref/run_id，不持久化 delta 正文或 run.result 全文。API 只投影当前 session 当前 job 的受限字段。
- 工作台 SSE marker 包含 feedback 更新时间与字符数，因此无需伪造会话版本就能通知刷新；该通知只发版本快照，由前端再 GET 当前状态。

## 独立 API GET

核对时间：`2026-10-11T16:18:58Z`。精确 session 为 `e20db5f3-f312-5238-8e12-7565759cca9d`，当前 v8，task=`a99ca650-f1fb-4a3a-ab3c-90b869511b4b`：

- 状态仍为 FAILED/failed，progress=null，错误码 HERMES_STREAM_INCOMPLETE；没有伪造成功或历史阶段。
- feedback：source_pages=5、received_chars=18265、固定摘要“结构解析未能确认”；没有当前任务的已校验结构计数。
- 旧保存结构 version=1 仍在，与父代理保留旧有效结果的说明一致。
- `/sessions/{id}/events` 返回 HTTP 200、text/event-stream，内容仅 `event: snapshot` 与 version=8，终态任务随后结束连接。
- 历史旧 native 全零、receipt 887 UNKNOWN 及关闭该旧 FAILED job 自动轮询采用安全诊断/修正证据，没有重新读取私密原始响应。

## 真实浏览器验收

环境：本机 Chrome，教师角色，现有 `127.0.0.1:3002/?session=...` 工作台。桌面采用当前窗口，另通过原生 DevTools Device Toolbar 核对 iPhone SE 的 375×667 CSS 视口。操作仅为切空白模板、滚动、展开/收起诊断、重新读取工作台状态和查看 DevTools。

| 操作/范围 | 观察结果 |
| --- | --- |
| 桌面当前任务反馈 | 卡片位于对话滚动区，显示“失败”和通俗中断说明，明确字符数不代表结构完整、系统不会自动重发；没有 0% 数字进度 |
| 安全计数 | 原卷 5 页、18265 字符、最近更新 23:38:33、已用时 2 分 12 秒；失败任务用时固定，没有继续虚增 |
| 展开诊断 | 显示 HERMES_STREAM_INCOMPLETE、run ID、task ID；未展示原始 JSON、题目正文或私有推理；未伪造旧阶段事件 |
| 旧结构区分 | 空白模板栏明确显示“已保存结构 v1”和“当前任务尚未更新此结构；以下为已保存版本”；旧 6 大题没有出现在当前反馈摘要中 |
| 375×667 窄屏 | 对话/文件分为标签页；反馈摘要和折叠诊断可见、可点击；展开后的长 run/task ID 能换行，对话可滚动，输入区未遮挡末尾内容 |
| 只读刷新 | 点击“重新读取工作台状态”，同一 v8 状态与反馈保持；DevTools Network 看到精确 session GET 和 sessions GET 均为 200，无新增任务 POST |
| 输入与按钮 | 输入保持为空，发送禁用且说明“请输入内容或添加附件”；未触发上传、发送、历史恢复、生成或审批 |
| 控制台 | 观察到 React/PDF.js 信息及扩展提示，未见本次反馈组件相关 JS 异常。Issues 有 1 项 CSP eval 阻止及 4 项表单 id/name 建议，未修改安全策略，未扩展排查来源；不声明全页零问题 |

结束后已退出 Device Toolbar、关闭 DevTools、恢复原桌面窗口；保留空白模板标签、折叠诊断和空输入。

## 后续明确授权的一次真实解析：补验 PASS

第二次本地复核后，用户明确批准当前五图最多一次真实结构解析，不生成整卷、不自动再发。父代理执行记录位于 live-admission.json、live-observations.json、live-result.json。新 job=`5a5724e8-5595-47bf-a250-ba69ac8948e7`，native run=`run_51aa668502e34874a0fc3b7bf28c78be`。admission 从会话 v8 到 v9，完成后会话 v10。

- 真实阶段记录为 preprocessing→parsing→validating→rendering→done，始末时间相差约 78 秒。live-observations.json 记录同一 v9 下字符数 11106→13893→17011→18397，最后进入 v10 COMPLETED；说明反馈没有依赖伪造会话版本更新。父代理另通过 Chrome 原生 UI 在无手动刷新时观察到 0→16390 的实时计数；此运行中浏览器观察采用父代理证据，不冒充独立验收者同期观察。
- 可信用量仅一条 task_ref=`workbench-structure-5a5724e8-5595-47bf-a250-ba69ac8948e7`，9530 input + 9836 output = **19366 tokens**；ledger 888 为唯一新增 SUCCEEDED，请求数 1，等于授权上限 1。账本与 usage_runs 采用 live-result.json 安全回读，本复核没有直接查数据库或再请求模型。
- 独立 GET 时间 `2026-10-11T16:32:20Z`：精确会话为 v10、该 job COMPLETED/done、error 和 error_code 均为空；结构为 **6 个大题、76 个叶子小题、12000 score_x100（120分）、9 项 unresolved**。feedback 的 18397 字符、76 小题与保存结果匹配。
- 独立 GET 本次模板 `9c7a272b-4554-4e22-88dd-b8365566547a` 的新空白产物：PDF `8887167f-d4ad-4d08-abef-ad782b825f38` 为 HTTP 200 / **80130 bytes**，DOCX `bb5fe33d-00c1-4338-a9bd-a92cfb1838b6` 为 HTTP 200 / **37251 bytes**；魔数、MIME、private/no-store 正确，DOCX 含 word/document.xml。未读取正文或再生成产物。
- Sol 后续纯文案将 done 映射为“完成”，独立源码核对通过；没有为该标签修改重跑构建。后续预览检查点还在真实 Chrome 看到“完成”、1分18秒、6大题/76小题/9项待确认的终态反馈。

## 限制

本次五图结构解析真实通过，保留 9 项待确认；不能由此保证以后中转不再断流、未知题型已映射或整卷可生成。当前产物为空白模板，不是新试卷。错误分支由 fake/源码与镜像验证；完整出卷、学科质量、整个 DEV-09 和其他历史问题未签收。最新文件预览与独立会话生成能力边界另见 `../workbench-preview-20261012/astra-review.md`。
