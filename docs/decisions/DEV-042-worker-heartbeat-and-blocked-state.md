# DEV-042 长任务心跳与阻塞状态

批准依据：2026-10-21用户要求修复后台/页面错误，并将此类问题持续记录到Notion。

本机Celery solo池在主消费线程执行长模型任务，真实Rabbit日志因60s未见心跳断线；任务返回后redelivery虽被数据库状态拦截，仍属于运行配置缺陷。普通启动和launchd wrapper统一由可测试共享helper生成threads/concurrency1命令，任务串行执行且AMQP事件循环不被占用；保留晚ACK、prefetch1、原状态/CAS/UNKNOWN保护，不关闭AMQP心跳。--without-heartbeat只指Celery事件广播。单线程池不提供进程强杀隔离，取消/未知对账仍由既有任务协议负责，不承诺崩溃零重投。

仅在业务active0、pending outbox0、budget RESERVED0及队列ready/unacked0时重启生产worker。隔离命名队列sleep对照验证未连接模型、未消费业务队列；生产恢复后核对线程配置/消费者/旧未知快照。无数据库迁移、模型/预算/权限改变。

workflow blocked优先于上次planning task；blocked/paused/cancelled/partial failure/ready不显示假进度或重规划按钮。题目完成≠文件生成，rendering+completed question task只表示等待排版。缺版式时显示本地分析入口，缺布局绑定仍阻断生成，不伪造锁定。当前复杂化学Word仅生成6页候选、0题绑定，其能力缺口另记OPEN；有预览不代表可用试卷。

开发时教材custom hook用官方React Refresh的reset标记使调用方在hook结构变更后重新挂载，避免复用旧hook槽位；未提交草稿可能回到已保存要求，不能把热更新当草稿持久化。当前加载/页面实测无新增React异常。

缺陷按现有AGENTS Bug流程先检索、记录复现/根因/修复/证据，再同步Notion原卡并回读指纹。未完成/待支持单独标OPEN，不以有Notion卡片代签验收。证据目录acceptance-runs/dev16-worker-ui-recovery-20261021。
