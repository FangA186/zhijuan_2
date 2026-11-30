# 后台恢复实测

用户明确要求重新启动后台。本轮恢复原com.zhijuan.local.worker和com.zhijuan.local.scheduler，保留API/Web及旧dev08服务；未改应用源码、未提交/推送/清理Git。

启动前确认无QUEUED/RUNNING/PAUSED；4个历史RECONCILING中解析任务已关闭自动对账，另外旧生成任务保持不重发。未派发outbox只有用户已取消任务，Worker入口会按CANCELLED直接返回，不调用模型。按既有plist核对程序归属后bootstrap两个服务，未绕过任务状态守卫。

实际结果：/readyz READY、reason_codes=[]；Worker与Dispatcher心跳新鲜；generation队列消费者1，messages_ready=0、messages_unacknowledged=0。Worker PID55417，Scheduler PID55419，沿用threads/concurrency1启动命令。

after-verification.json证明：用户会话仍v3，已取消任务快照选定字段均保持，旧活动任务ID/状态保持，全账本1150条的状态计数保持（UNKNOWN28、SUCCEEDED1118等），未新增模型调用。取消任务仅由已有outbox投递到Worker并按终态跳过，没有重跑或新建任务。

BUG-20261021-002当前恢复范围关闭为FIXED，Notion原卡同步回读。原服务KeepAlive=false的配置未擅自改变；停止/注销来源及长期守护策略尚未确认，不将本次READY说成永久修复。未测试新的付费出卷。
