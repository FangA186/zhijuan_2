# 精确本地部署

2026-10-22 15:20（Asia/Shanghai），先确认无QUEUED/RUNNING、outbox空、预算RESERVED0；4个旧RECONCILING、27个全账本UNKNOWN保持。

依次kickstart com.zhijuan.local.api、com.zhijuan.local.worker、com.zhijuan.local.scheduler，并restart zhijuan-workflow-20260922-live-budget-proxy-1。未执行stop-generation/start-local全流程，未动dev08旧实例或MQ。

HTTP8000 /health=200，GenerationJobService.runtime_readiness configured/runtime_verified/ready全true，database/broker/worker/dispatcher/author/solver/budget均ok。23项隔离回归及前端build通过。

教师页刷新后只点击一次“仅修复这1题”，会话31→32，job仍83f88d68-6d52-4852-a499-4bf6285f7bd7，slot015 resume5→6；其他已完成题和原蓝图保留，最终hash比较待补。首个新作者run_97d2d0843e5646c98fc1d54c9574eaf8；未重放旧run。
