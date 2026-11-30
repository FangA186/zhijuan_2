# DEV-16 本地Worker长任务心跳修复

根因：原solo池在消费线程直接执行长任务；388秒规划期间阻塞AMQP事件循环，broker按60秒心跳超时断开。任务返回后重连会重新领取未ACK消息；生产状态门禁此前阻止了重复模型请求，此修复不改该门禁。

修改：tools/local_worker_command.py统一threads/concurrency=1，任务在单独线程串行运行，消费循环继续处理AMQP心跳。tools/local_runtime_generation.py与原launchd wrapper均使用共享命令；tools/local_generation_service.py提供受测启动入口。保留晚ACK、prefetch=1、broker默认心跳及幂等；--without-heartbeat仍只关闭Celery事件广播。原dirty stop_generation过期PID清理改动保留。

验证：
- worker-offline-tests.log：34项PASS，覆盖实际普通启动hook、launchd入口exec参数、晚ACK/prefetch/未关闭AMQP心跳，以及原启动/停止安全检查。
- heartbeat-probe.json：真实现有RabbitMQ，唯一dev16-heartbeat-*专用队列，独立应用仅sleep14秒+无正文审计。配置心跳4秒加速复现，观察22秒；不import生产jobs、不消费generation、不调用模型。
- solo对照：仅发布1消息，却开始2次、完成1次，1次redelivery，记录broker断线，2次采样消费者0。
- threads修复：仅发布1消息，开始/完成各1次，redelivery0，无broker断线；全部22次采样consumer=1。
- 测试队列/交换器在finally删除，测试worker已退出。原始临时日志销毁，只保留安全计数/状态。初次fixture使用非持久非exclusive队列被当前Rabbit弃用策略拒绝，未发布任务；改为唯一durable测试队列并显式清理（probe-first-attempt.json），未更改broker策略。
- worker-code-lines.log：0维护文件超过200行。

部署边界：未重启实际worker/调度器，未新增业务任务/改DB/改.env。现运行进程仍使用旧启动配置，须root先核对active/unknown与既有run，安全停用后启动才能生效；不得把本报告当生产重启或业务验收。调度器命令不变。线程无法保证强制终止运行任务，仍依赖现有取消、状态门禁和只读对账；此处不关闭heartbeat、不提前ACK来掩盖问题。本次真实测试为缩短心跳周期的隔离sleep回归，未重跑388秒付费规划。
