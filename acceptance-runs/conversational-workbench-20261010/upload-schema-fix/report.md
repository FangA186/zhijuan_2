# DEV-09 上传 503 与本地 schema 修复记录

日期：2026-10-10。范围：处理本机工作台上传参考 DOCX 返回 503 的直接数据库 schema 原因。没有重启 worker 或调用模型。

## 修复前证据

- API 使用项目现有 settings 安全加载连接；只打印数据库名，不打印 DSN。确认当前库为 `zhijuan_local`。
- `generation_jobs`、`generation_job_outbox`、`workbench_sessions`、`workbench_files` 已存在；`exam_templates`、`exam_template_versions`、`exam_template_document_sources`、`exam_template_document_drafts`、`exam_template_private_answers` 不存在。
- 迁移前活动任务为 0、未派发 outbox 为 0。用户会话当时 version=1、关联解析任务为 0。
- 读取 `database/006_templates_and_search.sql` 与 `database/008_template_document_drafts.sql`：均只有 `CREATE TABLE/INDEX IF NOT EXISTS`；008 外键依赖 006 的 `exam_templates`。没有删改旧数据的语句。007 与本次 upload admission 无关，没有执行。

## Schema 修复

在 `zhijuan_local` 按顺序执行 006、008。所需表以及 `TemplateDocumentRepository.create_upload` 直接依赖的列现已存在。未迁移共享/生产库，未清库，未重启 worker。

## 上传 admission 检查偏差与处置

本次尝试用合成空白 DOCX 检查 admission，原意是通过临时 schema 隔离 outbox。但检查脚本构造了带隔离 `search_path` 的 DSN，却没有把它注入 `DATABASE_URL`；实现因此仍读取默认 `zhijuan_local/public` 连接。本次不作为隔离成功或上传验收证据。

只读定位到合成任务 ID `b03e8b13-7dae-4cb4-bede-707679c5d86e`，状态 `FAILED`，outbox 已标记派发；关联的唯一合成模板 ID 为 `7378547c-1b43-4404-9241-23cf6ddc0513`。其模板、来源、草稿及工作台文件引用各 1 条。合成文件写到临时目录，`TemporaryDirectory` 退出时执行了目录清理；没有独立核对 DB storage key 所对应的临时路径。用户会话版本现为 2，task 指向该合成 job；未改原对话文本或用户附件。由于 outbox 已派发，不盲目取消或重试；未删除 DB 审计记录、未回退用户会话。

在发现 DSN 配置遗漏后、收到停止指令前，曾用一个未在 public schema 建立的临时 session 再尝试定位隔离接线。由于调用仍使用默认 public DSN，admission 在锁定会话时以会话不存在失败；该事务回滚，隔离 schema 随后删除，未产生第二条 public 任务。收到停止指令后没有再运行验证。

该 job 的 `usage_status=unknown`、run_id 数量为 0、没有 usage 字段。当前没有模型运行 ID 或用量证明，因此费用状态未知；不能将其表述为确定未计费。父代理已收到 job/template ID、会话变化和处置状态。

## 精确补偿与最终只读状态

在同一 PostgreSQL 事务中锁定并核对会话和 synthetic job。补偿前已把 synthetic 会话 task 字段及唯一 workbench file 引用的可恢复元数据写入 `recovery-before.json`。围栏验证 version 仍为 2、task.id 仍精确指向上述 FAILED job、关联 synthetic file 引用恰为 1，且该 job 创建后没有消息、命令、其他文件或该会话活动 job。满足后仅移除该条 synthetic `workbench_files` 引用、清除 `snapshot.task` 并将会话版本递增至 3。保留 generation_jobs、generation_job_outbox、exam_templates 及其 source/draft 审计行；没有删除模板记录或回退版本。

补偿后只读核验：数据库仍为 `zhijuan_local`，会话 version=3、task 字段不存在、该 synthetic template 的工作台文件引用数为0、会话活动 job 数为0；失败 job 仍为 FAILED。核验快照保存在 `recovery-after.json`。用户原消息正文与原上传附件未读取、未改动。

## 合成任务失败阶段补充核对

父代理按安全错误白名单只读匹配该精确 job：`error` 完全等于“模板原件不存在”；`has_hermes_run_id=false`、`has_usage_runs=false`、`has_run_ids=false`。结合源码 [structure_worker.py](/Users/fangzengxing/zhijuan_spec_v1_4/services/workbench/structure_worker.py:65)，`_prepare_bundle` 在创建 `TemplateStructureRuntime` 或调用 `agent.parse` 前读取原件；`TemplateFileStore.read` 在文件不存在时抛出该错误。因此本次合成任务在源文件读取/预处理阶段失败，未进入模型调用。此次判断只基于白名单错误与本地调用顺序，没有读取模型私有日志。

没有 provider 调用或用量记录；仍未读取 provider 账单，也不据此给出费用数字或账单结论。

## 结果边界

模板表和列存在已验证。由于 admission 检查未能隔离、任务已派发且 FAILED，本报告不宣称上传 admission、worker 解析或参考卷页面功能通过。没有在停止指令后重跑 admission；没有运行全套测试、构建或浏览器操作。Bug 展示页已写入并回读核对标题、状态和正文：[BUG-20261010-002](https://app.notion.com/p/3f5a7a41f60a8173949cd92066e21195)。
