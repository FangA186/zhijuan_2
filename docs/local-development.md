# 本机工作台启动与生成服务状态

常用入口为 `http://localhost:3000/`，默认连接 `http://localhost:8000/v1`。项目资料页独立读取文件，能打开资料页并不证明出卷后端配置完整。

## 一键启动本地工作台与生成服务

在仓库根运行 `./tools/start-local.zsh`。脚本可从其他目录调用：它会启动 Docker Desktop（若尚未运行），只启动本项目已有的 `zhijuan-workflow-20260922-pg` 容器，核对连接确实指向 `zhijuan_local` 且任务表齐全，再启动后端 8000 与前端 3000。已有健康的本项目进程会复用；无响应的本项目进程会先正常停止。其他项目占用端口时脚本报错，不接管，也不创建新数据库。

默认还会恢复现有调用记录代理、命题与隔离盲解 Hermes 网关，并调用 `tools/local_runtime.py` 安全启动 RabbitMQ、Worker 和调度器。启动前要求当前库没有活动作业或待投递消息，以免自动续跑旧任务；完成后必须由 `/readyz` 确认为 `READY`。本地链路依 DEV-013 不设请求/金额总上限，教师主动发起生成可产生真实模型费用。若只需编辑草稿，用 `./tools/start-local.zsh --workbench-only`。

API 和前端由 macOS `launchctl` 托管，运行日志分别在 `.runtime/logs/api.log` 和 `.runtime/logs/vite.log`。重复执行不会重启健康进程。启动脚本不会自动发起出卷或模型请求，也不会重建容器、清库或重置费用账本。

托管的 API 不启用 `uvicorn --reload`：此前文件变更时，长连接可能使旧进程卡在关闭阶段。修改后端代码后先核对没有活动生成/规划任务和待投递消息，再执行 `launchctl remove com.zhijuan.local.api`，随后运行 `./tools/start-local.zsh --workbench-only` 启动新进程。页面的就绪检查和草稿读取有超时；API 无响应时显示未知状态及重试入口。

## 当前本机存储

2026-09-22 已将常用 8000 服务连接到本地 PostgreSQL 的独立 `zhijuan_local` 数据库（127.0.0.1:55432）。沿用本项目之前创建的 PostgreSQL 容器；与验收数据库分开。原草稿、题目和版本已先备份，再复制到该库；未清空验收库或其他项目库。

数据库连接保存在仓库根目录被 Git 忽略的 `.env` 的 `DATABASE_URL` 中。已有 DeepSeek 设置保留；不要把 `.env` 或带口令的连接串加入交接或提交。首次新环境须先在专属本地库执行 `database/003_generation_jobs.sql`、`004_generation_exam_state.sql`；不要将这些本地表当作正式多租户生产迁移。

在仓库根运行：

```bash
# 本机已存在该容器；不要在新机器直接照搬容器名称。
docker start zhijuan-workflow-20260922-pg
.venv/bin/uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload
```

另一个终端在 `apps/web` 运行 `npm run dev`。默认 API 地址已指向 8000；仅使用其他明确的环境时设置 `VITE_API_BASE_URL`。API 加载根 `.env`；修改该文件后重启 API。`ZHIJUAN_SKIP_DOTENV=1` 仅供显式注入隔离配置的测试等用途，使用该开关时不会加载 `.env`。

## 哪些操作现在可以进行

数据库连接正常且没有任务时，当前任务 GET 返回 404，前端将其解释为“没有任务”，而不是服务故障。出卷设置可读取、修改和预览蓝图。

真实生成还需要 RabbitMQ、消费任务的 Worker，以及分别配置的命题/盲解 Hermes 网关。`/v1/health` 的 `generation` 给出这些配置项的布尔状态，不返回连接串或令牌。`configured=true` 只说明设置齐全，不证明进程存活或教学质量通过；`runtime_verified=false` 明确这一边界。

配置未齐备时，页面说明当前可编辑/预览并禁用“确认并开始”；后端也以 503 拒绝创建任务，不进入空队列或模拟成功。仅有 DeepSeek Key 不表示完整生成环境就绪。

调用记录账本沿用原数据，脚本不会清零或自动发起模型请求。`/readyz` 只证明组件运行，不证明题目质量、费用总额或当前旧作业可以重新生成。

## 本地试卷资料查看器

在仓库根运行 `.venv/bin/python tools/paper_viewer.py`，打开 `http://127.0.0.1:8089/`。页面只读展示 `reference-papers/catalog.json` 已登记的试卷及本地 PDF、Word、图片；支持教材维度筛选、PDF/图片预览和 Word 下载。资料缺失时显示空状态。此工具只监听本机，不启动试卷采集或模型调用。

2026-09-29 起，蓝图改由 Hermes 规划 Agent 设计；编辑范围不计费，点击规划会调用模型。新增输出契约需要重载结构化代理与Worker，详见 [规划Agent使用与重载](planner-agent.md)。原规则预览不再作为模型失败后的替代结果。

## macOS 本地图片文字识别

本机词汇页识别使用 Apple Vision，在设备本地处理图片，不调用模型或OCR网络服务。需要 macOS 和 Apple Command Line Tools；首次编译前可用 `xcrun --find swiftc` 确认工具链可用。缺少 macOS Vision 或 `xcrun` 时会明确失败，不回退执行旧版 `tools/bin/mac_vision_ocr`。权威实现为 `tools/mac_vision_ocr.swift`，由 `tools/vocab_ocr.py` 按源码 SHA-256 编译并缓存到 `.runtime/native-ocr/`；识别设置为准确模式，优先简体中文、繁体中文与英语，关闭自动语言识别。首次编译限时90秒，每张图片识别限时45秒；超时或识别失败不会伪装成空文本。

参见 Apple Vision 官方说明：[Recognizing Text in Images](https://developer.apple.com/documentation/vision/recognizing-text-in-images)。

## 扫描型 PDF 模板提取

模板解析逐页先取 PDF 文本层；仅对无可提取文字的页渲染为图片并用同一套本地 Vision OCR。单个 PDF 不超过15 MB和100页，无文本页最多OCR 4页；超过上限会生成明确阻塞项（例如 `PDF_OCR_PAGE_LIMIT_EXCEEDED`），剩余页保留为缺页，不能标记为完整模板。缺少 Vision/Apple Command Line Tools 显示 `OCR_PLATFORM_UNAVAILABLE`，渲染器失败、OCR空结果和超时也会保持阻塞。

每页PDF渲染最多15秒，单页OCR最多45秒，首次本机编译最多90秒；整份PDF处理上限160秒，检索任务的绝对 `deadline_utc` 优先，接近截止时会用剩余时间缩短子进程超时或拒绝未完成读取。pypdf页文本提取在当前进程同步执行，页数/文件大小有限并在页间检查剩余时间；它不是可强制终止的独立CPU沙箱，单页pypdf解析中的运行时间无法被抢占。

DEV-16：本机 Worker 统一通过 tools/local_worker_command.py 使用 threads/concurrency=1，让长时间 Hermes 等待在任务线程执行，AMQP 消费循环持续处理 RabbitMQ 心跳；不关闭 broker heartbeat，晚确认与 prefetch=1 保持。--without-heartbeat 仅停用 Celery 事件广播，不是 AMQP 心跳开关。普通启动和已有 launchd wrapper 使用同一命令。改配置不会替换正在运行的 Worker；部署前先核对活动任务及未知任务，明确停用再启动，不能因断线自动重新发起模型调用。线程池不提供强制中断运行线程的保证；取消与未知结果仍走现有状态门禁和只读对账。

## PostgreSQL 调用账本（2026-11-05）
调用代理已不再使用SQLite。先在目标PostgreSQL内以事务执行`database/012_model_call_ledger.sql`，再为代理配置仅能读写`model_call_ledger`的专用角色，将连接串通过`ZHIJUAN_BUDGET_DATABASE_URL`传入容器。容器连接本机可用`host.docker.internal:55432`；不要把宿主`127.0.0.1`直接当成容器内数据库地址。
使用`infra/workflow-acceptance/Dockerfile.budget-proxy`构建代理镜像。当前本机专用连接配置在受限的`.runtime/budget-postgres.env`；不要输出、提交或打包该文件。原/tmp账本已停用，旧记录按用户授权不恢复。
数据库集成测试要求显式注入测试用DATABASE_URL，使用自动清理的`ledger_test_*`隔离schema，绝不在正式账本写测试数据。运行`tests.test_postgres_call_ledger`可核对并发与回执语义；不要只凭容器启动判定恢复，应读取`/v1/readyz`与当前会话的`execution_runtime`。
