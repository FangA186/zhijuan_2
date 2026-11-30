# DEV16 独立只读评审

结论：当前变更未发现阻断项，可进入 root 的受控运行/浏览器验证。此次评审不操作服务、不重新消费任务、不调用模型、不写数据库。

worker_command 统一两个启动入口为 threads/concurrency1。任务仍串行，但 AMQP consumer event loop 不随同步业务任务阻塞。保留 task_acks_late=True、prefetch_multiplier=1、broker heartbeat 非零；without-heartbeat 仅禁 Celery event 广播。没有更改 task_ref、幂等或 UNKNOWN 业务规则。生产 app 仅声明 generation 队列，新启动 helper 未注入 QA 队列或消费参数；launchd wrapper 与普通 runtime 复用同一命令和原环境加载器。

只读复核真实隔离探针：独立 QA app/唯一队列/独立exchange/routing key，只执行14秒sleep，未导入业务jobs。已保存证据显示 heartbeat4秒时solo有2次start、1次redelivery、broker断线；threads仅1次start/done、无redelivery且22次采样consumer始终1。这支持当前同步任务阻塞心跳根因；不代表进程崩溃时不会重投，也不替代业务幂等。线程池不提供强制中止卡死线程的隔离，本改动未声称新增此能力；现有网络/转换期限与外部未知对账仍须保留。

UI blocked分支在任何动态进度/重试按钮前静态返回，显示受信summary及处理前提，没有重新规划/重发callback。RECONCILING不提供重发。缺版式入口只调用onPrepare，未锁版、未调用生成；自动LOCKED/teacher审核规则未改变。useTextbookSelection仅增加refresh reset，教材显式选择要求保留。原卷结构提取与完整配图/native fidelity仍是不同能力。

独立验证：tests.test_local_worker_command + tests.test_local_runtime 共34 PASS；frontend_generation_progress_state + frontend_textbook_selection 共8 PASS。均离线，未重跑Rabbit探针。页面实际角色/桌面窄屏/刷新/网络与控制台由root验证，本报告不宣称APP-E2E或产品验收通过。
