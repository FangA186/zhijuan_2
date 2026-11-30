# API与Worker重启

2026-10-29，用户明确要求重启。

重启前：业务库无QUEUED/RUNNING任务；outbox未投递0；generation队列ready/unacknowledged均0、consumer1。8项RECONCILING和2项PAUSED保留。

只对核验命令行和项目cwd的8000监听API与当前Worker发送TERM，两者均正常退出；重新启动API PID81686、Worker PID81710。没有重启调度器或8018隔离测试环境，没有重发模型任务。

重启后：API HEALTHY，engine=deepseek_harness；generation.ready=true，reason_codes为空；Worker与dispatcher心跳正常，队列仍为0/0/1。运行中的OpenAPI确认LockRequest.fidelity_policy默认major_layout_v1。10项历史任务的状态与usage在本次前后比较一致。

本次只验证服务重启与新代码装载，不等于实际试卷生成或浏览器视觉验收。既有冗余scheduler进程未在本次重启中清理。
