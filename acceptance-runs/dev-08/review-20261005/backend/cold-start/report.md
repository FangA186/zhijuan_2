# BUG-20261005-004 冷启动修复

root实际启动Worker时发现partially initialized repositories；API既有导入顺序与同进程79项回归未暴露此问题。

根因链路：`services.worker.jobs → services.api.repositories → job_repository_outbox → services.exam.question_revisions → services.exam.__init__ → job_service → services.api.repositories`。revision mixin也有相同方向的顶层import，单移outbox不足以断环。

最小修复：将两个repository模块的question_revisions helper导入移到`results`、`current_results`、`revise_candidate`方法体。保留原helper与所有验证规则，不修改exam包、不增加lazy框架。

修前证据`failure-before.txt`：5项cold检查中4项失败，完整保留循环导入trace。修后`tests-after.txt`：25项直接回归PASS，其中5项独立子进程检查API、repositories先导入、Worker app、Scheduler首个tick（注入noop dispatch/reconcile）、Celery CLI `worker --help`解析真实app。子进程只传PATH/HOME/LANG/TMPDIR、SKIP_DOTENV及本机不可达端口AMQP地址，不传数据库或模型key，不启动consumer。

初次修后测试用memory broker，被现有“必须RabbitMQ”门禁拒绝；改为只用于解析的`amqp://127.0.0.1:1//`，未改产品规则。

`postgres-after.txt`：6项真实隔离PostgreSQL编辑/并发/append-only/HTTP契约回归PASS（新测试专库zhijuan_dev08_review_20261005），方法内导入未影响保存与读取。代码行数和diff检查通过。实际服务启动与heartbeat恢复由root独立执行；这些导入/CLI检查不代替运行健康验收。

变更影响：只延后helper导入时间；数据、API合约、计费及审批行为不变。root明确授权BUG004最小修复与cold checks；未提交或推送，未启动实际worker/scheduler。
