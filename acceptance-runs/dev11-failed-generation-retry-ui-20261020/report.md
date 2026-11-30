# DEV-11 学生卷失败题显式重试入口（前端）

2026-10-20，关联BUG-20261020-002，已执行本轮Bug检索。只改前端客户端、类型、小组件、hook及测试；无后端、数据库、worker、模型、服务操作或提交。根任务与reconciliation负责实际准入及真实点击。

## 行为

新增“重试失败题”小组件，文案明确：已完成题将保留，仅重试失败题；会新建模型调用，可能再次计费，旧运行及费用记录保留。没有自动触发，也不通过重新规划入口重做全卷。

只依后端generation_retry可信资格显示，并要求当前task终态PARTIAL_FAILED、task.id与workflow.generation_job_id都等于generation_retry.generation_job_id。动作还要求student_only（优先workflow模式、回退spec）、job_version为正整数、非busy/待核对、workflow非planning/generating/rendering。active/UNKNOWN/RECONCILING及其它状态不能调用。

客户端POST `/v1/workbench/sessions/{id}/retry-failed-generation`，JSON仅 `{generation_job_id, authorize_new_call:true}`，If-Match是当前会话版本，Idempotency-Key为显式操作的key。后端负责原native证据、冻结上下文、仅FAIL槽与CAS复核；前端不自行将费用未知视为零。

## 不确定结果与轮次

复用语义重试的同一authorizedRetryOperation/authorizedRetryPending实现。POST前sessionStorage保存key；网络/408/429/5xx未知后保留key，只GET读取，不循环新POST。权威数字409/422明确拒绝才释放本次匹配key与sent，hook刷新GET后允许再次显式操作；不按message猜测。

与后端协商generation_retry.job_version：latch由session+generation_job_id+终态job_version组成。session版本变化本身不释放未知latch。同job下一轮明确失败后job_version改变，才是独立显式重试轮次；不会被上轮已接受操作永久禁用。

## 验证

`node --test tests/frontend_failed_generation_retry.test.mjs tests/frontend_semantic_retry.test.mjs tests/frontend_conversation_reconnect.test.mjs tests/frontend_conversation_workflow.test.mjs`：17项PASS，无跳过；tests.log。

新增5项测试覆盖资格/身份/模式/活跃状态拒绝、可见费用与保留说明、禁用click无副作用、unknown POST重建与session刷新只GET、同job新终态轮次、known409/422 vsunknown503/408/429/500/网络、精确授权请求与headers。原语义retry共用helper的安全用例保留通过。

apps/web `npm run build`：PASS；build.log。维护文件均低于200行：useConversation187、ConversationalWorkbench168、现有reconnect测试174；组件和请求逻辑分别拆为小文件。

## 边界

浏览器未验证；本报告不声称APP-E2E/学生卷最终生成或视觉验收通过。实际当前生成先等待终态，后端可信证明就绪后由root操作按钮，核对只重试失败槽、旧结果/run/费用记录保留及刷新/下载链路。
