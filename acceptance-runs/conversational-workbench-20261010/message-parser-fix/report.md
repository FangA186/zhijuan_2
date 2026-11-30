# DEV-09 工作台消息接口修复

日期：2026-10-10。范围仅限 `POST /v1/workbench/sessions/{session_id}/messages` 的 500 与已终止任务快照仍拦截消息。

## 修前根因与修复

- `WorkbenchRepository.admit_message` 从 `workbench_commands.request_hash` 查询幂等状态，但 `009_workbench_sessions.sql` 将 `request_hash` 持久化在 `workbench_messages`；该查询触发 PostgreSQL `UndefinedColumn`。现在从消息表读取 hash，重复消息仍在 advisory lock 和原事务内比较相同 digest，冲突仍返回 409。
- admission 返回值未赋给局部变量，路由随后访问未定义的 `message`。现在使用 admission 返回值处理缺失会话分支。
- 快照里的 task 可能仍为 QUEUED，而其持久 generation job 已 FAILED。现在在同一事务读取并锁定该 job，以真实状态决定是否阻止新消息；job 查无记录时仍按快照活动状态 fail closed。没有清理或覆盖任何既有用户任务。
- 检查直接调用方 `command_worker` 未发现相同的 request_hash 列查询或 admission 返回变量误用。

## 最小回归

执行 `ZHIJUAN_SKIP_DOTENV=1 .venv/bin/python -m unittest tests.test_workbench_message_admission -v`，3 项通过：终态 job 覆盖 stale QUEUED、消息幂等重放/冲突、路由正常返回与缺失会话 404。测试中 `psycopg.connect` 被设为失败保护；repository 使用 fake connection，handler 使用 fake repository 与 snapshot，未访问真实数据库，也未发送 HTTP POST。

## 父代理提供的运行态证据

见 [runtime-receipt.json](runtime-receipt.json)：API health、readiness、工作台会话读取均为 HTTP 200；运行 API 报告独立 `template_parser` gateway configured，worker 与 dispatcher ready。用户会话仍为 version 4，旧 FAILED job 未重试。该回执没有触发模型任务，parser toolsets enabled 为空。API、worker、scheduler 与 budget-proxy 在确认活动任务和待投递均为 0 后完成加载/重启；本报告不扩展到旧 8018 验收服务。

原有独立 parser 容器已运行，但 API/worker 进程未加载其本机隔离配置；父代理通过既有 `.env` 加载方式接通独立 profile，沿用已批准 parser 模型，没有复用 author/solver。结构解析模型调用及完整上传流程没有重放或实测；runtime readiness 不代表解析通过。provider 账单未核验，不记录费用数字。

安全审计：此前本地 parser access credential 曾被终端输出意外暴露，没有复制进源码或报告。父代理用相同固定镜像与原隔离边界轮换独立 parser credential；旧值已被拒绝，新值认证探测返回 200。provider credential 未改。

本报告不代表 DEV-09 整体验收；Notion 展示卡已更新并回读：[BUG-20261010-003](https://app.notion.com/p/3f5a7a41f60a8124867ae43e35e3e31b)、[BUG-20261010-004](https://app.notion.com/p/3f5a7a41f60a81948da7da5bb1923dd2)。
