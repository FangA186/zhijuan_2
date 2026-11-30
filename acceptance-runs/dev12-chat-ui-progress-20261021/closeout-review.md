# d713 专用本地终态校正独立评审

结论：允许 root 在既有授权范围内执行一次所审事务 CAS，将此任务业务状态校正为 FAILED。此结论仅适用于硬编码绑定的 d713 / session0207 / template7368 及当前 v7 / session v2，不是通用 UNKNOWN 恢复规则。评审未写数据库、调用模型或重新投递。

## 证据

逐一读取 runtime-before、process-before、service-bootstrap、runtime-after、deadline-safe 与 closeout-audit-dryrun。审计所列八个证据文件 SHA 均与现物一致；三个部署源码 SHA 均一致。启动前任务 QUEUED v1 无 started，唯一未投递 outbox107，旧 worker/scheduler PID 已死，Rabbit consumer0；新启动后同 outbox 首次投递，任务首次 started=09:51:51.210937 UTC。持久请求 deadline=09:50:42.676156 UTC，早于此次执行。

检查实际启动入口：固定工作目录内新 Python/Celery solo worker 加载本仓库源码；所审 runtime 显式把 job.deadline_utc 传入 RunRequest。runner 的已核 SHA 与早于启动的文件时间对应现物；其 expiry guard 在 build_run_body 和唯一 POST /v1/runs 之前。因此该首次执行不可能越过过期 guard 发起 POST。这里使用可信本地部署及执行控制流推导，不以无 receipt、无 runID 或 native index 无记录作为证明。原具体错误码已被旧映射覆盖，不能声称恢复了它。

## 事务与保留

所审 helper 严格绑定 job/session/source revision/SHA、版本、状态、角色/model/task_ref、实际时间及审计摘要，拒绝任何正向/输出/usage/活动证据。repository 锁 job/session/source/outbox，比较完整现物快照并要求无结果；变更两张业务记录时检查 CAS 行数。没有 outbox INSERT、请求调用或 deadline 延长。第二次执行或任一版本/结果竞争会拒绝。

费用仍 unknown，原 error/deadline/usage/run associations 保留；新增分类明确 inferred_from_trusted_control_flow、original_code_recovered=false、cost_known=false。不得生成 NEVER_DISPATCHED 账本证明，不得把费用改零，不得用本结论重放旧任务。执行时任一 CAS 不符即停止并保留待核对，不得刷新 expected 快照绕过本次评审。

## 验证与限制

独立 tests.test_structure_local_closeout 4 项 PASS，覆盖精确正例、其他版本/身份/正向证据拒绝、事务无新 outbox、竞争和已有结果写前拒绝。此前期限/回执 7 项与进度/轮询 4 项已独立 PASS。

这是受信本地运维证据的特定业务校正审查，不是供应商费用结算证明或生产题目/排版验收。文件时间与本地部署入口属于既定可信开发环境证据，不声称具有外部不可伪造签名。

## 终态进度卡补充复核

只读复核 analysisProgress.ts / ConversationAnalysisProgress.tsx 及专项测试，独立 frontend_analysis_progress 4 项 PASS。FAILED 仅在关联消息仍为 PENDING 时显示停止卡；已有消息 FAILED 执行结果则不重复创建此卡。COMPLETED 不进入该视图；RECONCILING 仍保留待核对。停止卡无旋转、无定时器、无阶段列表、无阶段/总耗时或最近输出动态时钟，错误展示来自服务端安全 task.error，未引入模型原文。实际浏览器终态可见性由 root 另行验证，本次不代签。
