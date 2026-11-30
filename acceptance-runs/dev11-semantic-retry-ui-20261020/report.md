# DEV-11 显式保留对账并新建语义校正：前端开发记录

2026-10-20。关联 BUG-20261020-002，已执行本轮bug_memory检索。仅前端实现、离线验证与构建；无模型调用、数据库写入、重启、提交。后端由reconciliation代理负责，根任务统一维护Bug/Notion/影响与handoff记录。

## 行为

新增小组件 SemanticRetryAction，只有后端 semantic_retry.eligible=true、task为RECONCILING、task.id与previous_job_id一致才展示专用入口。busy、已提交待核对、planning/generating/rendering均禁用。UI不根据error字符串或预算账单UNKNOWN自行推断资格。

可见说明：上次任务已中断，费用仍待核对；继续会新建一次模型调用，旧记录保留。按钮为“保留对账并重新校正”；普通语义校正入口的未知任务禁用逻辑保留。

客户端调用 POST `/v1/workbench/sessions/{id}/semantic-rebind-retry`，传当前会话版本If-Match、Idempotency-Key以及JSON `{previous_job_id, authorize_new_call:true}`。没有自动调用。点击前将key写入以session+previous_job_id隔离的sessionStorage；未知POST后保留原key、禁止再POST，普通刷新只GET读取。重复操作、不同key及页面刷新重建operation均不产生第二次调用。存储不可用时安全禁用。

## 验证

- `node --test tests/frontend_semantic_retry.test.mjs tests/frontend_conversation_reconnect.test.mjs tests/frontend_conversation_workflow.test.mjs tests/frontend_structure_repair.test.mjs`：14项PASS，无跳过；tests.log。
- `npm run build`（apps/web）：PASS；build.log。
- 新测试覆盖可信资格/任务归属、active和非RECONCILING拒绝、禁用按钮无事件、旧费用说明、未知POST重建operation只GET、授权与版本/idempotency请求。
- 维护文件均小于200行；useConversation 178行、ConversationalWorkbench 165行、conversation types139行；细节拆至独立组件和request helper。

## 边界与后续

浏览器未验证，不声明APP-E2E或页面验收通过。最终实际点击由root执行，随后核对网络、刷新、新旧任务及预算账本记录；旧UNKNOWN不得显示为零费用。本前端信任后端eligibility，因此已向root/reconciliation明确：只有可信native failed/nooutput证据才能令eligible=true，不能仅以“可去GET核验”授予资格并显示已中断事实。

后端契约收尾：已只读核对 `semantic_retry_projection.py`，其在相同会话/源revision/freeze及单semantic run候选条件下进行可信native GET核验（2秒），调用native_failure_evidence，任何失败均eligible=false；仅明确failed且无输出/usage/partial才投影true。与本前端严格资格判断一致，不需放宽。

## 明确拒绝与未知结果的补充边界

已核对ApiBase.responseJson：非成功HTTP响应生成Error并保留数字res.status，供状态码判断，不按message猜测。专用retry仅对权威数字409/422释放**本次相同key**的sessionStorage记录及sent标记；useConversation随即清当前mutation并GET刷新，之后才允许新的显式尝试。网络错误、408、429和5xx保留原pending key，后续仍只GET；没有自动重新POST。提示增加“可能再次计费”。

新增known409/422与unknown503/408/429/500/网络（包括误导性409 message）回归；本轮直接范围共16项PASS，前端重新build PASS。浏览器仍由root验证。
