# PostgreSQL账本切换与恢复
2026-11-05，DEV-10，BUG-20261105-002。用户批准弃用SQLite、放弃旧账本；未删除业务历史。

- 原失败：账本目录为空，代理503 budget_proxy_ledger_missing；worker/dispatcher心跳过期。
- 实施：四张调用账本表迁到现有zhijuan_local.model_call_ledger；专用最小权限角色；无SQLite运行回退；新代理镜像固定psycopg版本；停止旧代理；重启后台执行服务与API。
- 直接影响：tools/live_budget_*、database/012_model_call_ledger.sql、compose和代理Dockerfile、配置说明、PG测试夹具；API字段与前端发送条件不变。
- 不变量：先记账再请求；原子计数；任务唯一绑定；UNKNOWN保持；不存在旧回执不推断零调用；命题模型/权限/公开投影未改。
- 测试：final-tests.log，87项通过，含12项真实PG专项；构建镜像通过；200行检查通过。测试使用临时PG schema与mock传输，不调用模型。
- 广泛测试初次尝试存在旧Chat Completions路径、旧output_chunks导入和固定旧模型配置不兼容（regression.log）；未删除这些用例或放宽生产规则，不能声称全量测试通过。已迁移相关账本夹具供后续用例维护。
- 实际只读验收：readiness.json中所有组件ok=true；session.json中execution_runtime.ready=true且can_upload/can_message=true。
- 数据：database-check.json，生产调用数0；7 PAUSED/9 RECONCILING保持，无排队/执行作业；不恢复丢失旧账。
- 浏览器未验证：CUA两次连接超时，未替用户发送或刷新页面；未做桌面/窄屏APP-E2E，不代签整卷流程。
- 不涉及前端视觉改变，无新增公开发布、提交或推送。
- 部署与恢复：决策2026-11-05-postgres-call-ledger.md；保留PG记录，禁止回切空SQLite；本轮不新增备份定时任务。
