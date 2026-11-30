# 调用账本统一使用 PostgreSQL

状态：用户批准实施。2026-11-05用户明确要求不再使用SQLite，不恢复旧账本数据，全部使用pgsql。

## 原因与范围
调用代理的账本位于/tmp，文件缺失后代理503。午夜系统清理与目录时间吻合，但没有逐文件删除审计，删除原因仍为推断。
本次将调用计数、reservations、admission_fences、provider_terminal_observations统一保存到现有PostgreSQL的model_call_ledger schema。业务数据库保持原有试卷、附件与会话。未迁移第三方框架内部存储或文件产物。

## 迁移与权限
执行database/012_model_call_ledger.sql，以事务显式创建schema；请求路径不自动建表。用户批准从新账本起点记录，不导入丢失历史、不清理业务表。旧回执不存在返回404/NO_ADMISSION_PROOF，不能证明旧调用从未执行。
本机应用到zhijuan_local。代理专用zhijuan_call_ledger角色只有schema使用、表SELECT/INSERT/UPDATE和序列使用权限，没有DDL/DELETE权限。DSN通过ZHIJUAN_BUDGET_DATABASE_URL注入，不能放入源码或日志。
镜像使用Dockerfile.budget-proxy和固定psycopg 3.3.6。Compose移除/ledger绑定，改为PostgreSQL连接；本机受限环境文件位于.runtime/budget-postgres.env，不纳入版本控制。

## 并发、恢复与备份
调用计数与reservation在同一事务提交；任务绑定唯一约束、事务级advisory lock和行锁保留并发拒重。终态写入冲突回滚，不把UNKNOWN或未知用量升级成成功。
旧容器已停止并禁止自动重启；现有代理名称和网络别名保留，后端/worker/scheduler已恢复。7条PAUSED和9条RECONCILING未重发，新账本调用0。
新schema属于主库，可随完整pg_dump备份；本轮没有新增定时备份任务或声称已验证灾备。
如部署失败，停止新代理、保留PG表与当前记录，修复后继续；不回切丢失的SQLite，不自动清空账本。

## 回归与限制
87项针对性回归通过，覆盖真实PG并发记账、绑定、拒重、负向证据、缺schema、事务回滚、只读接口和SSE未知结果。
运行时readyz与当前会话execution_runtime均READY；未触发模型、未执行整卷命题。
浏览器控制连接超时，浏览器未验证。旧Chat Completions测试和已移除output_chunks入口与当前Responses代码不兼容，广泛测试尝试未全通过，保留记录，不作为本轮绿色证据。
证据：acceptance-runs/postgres-ledger-20261105/。
