# DEV-09 统一发送开发交接

## completed

- `useConversation.send()` 无附件时沿原文本 API 发送；有附件时只发一次上传解析请求，可只发附件，也可同时带最多 8000 字命题要求。请求签名包含附件 SHA-256 与规范化文字；请求未知失败保留输入和幂等键，忙碌期间阻止重复操作，版本冲突才清除旧键。
- `UploadRequest.text` 可选，空文本旧请求保持原请求哈希。新上传的文件、命题要求消息、会话版本、解析 job 与 outbox 在同一数据库事务提交；消息记录附件资产 ID。请求哈希绑定文件内容和非空文字。
- 复用现有 `structure_only` 隔离解析 job。成功后在保存结构/空白文件的事务中更新用户消息并追加真实完成回复；明确失败/取消也追加终态回复。未知结果维持 RECONCILING，不伪报成功、不自动新建解析 job。
- 上传准入以被引用持久 job 的真实状态判定活动任务，避免缓存的 QUEUED 覆盖实际终态。
- 对话命令 schema/Skill 增加明确撤销指令，并调用已有安全撤销服务；没有可撤销项或请求被否定时拒绝执行。

## 文件清单

- 客户端：`apps/web/src/pages/conversation/useConversation.ts`、`apps/web/src/lib/apiWorkbench.ts`。
- API 与解析：`services/api/routes/workbench_routes.py`、`services/workbench/uploads.py`、`services/workbench/template_upload_link.py`、`services/workbench/structure_worker.py`、`services/template_documents/reconciliation.py`。
- 会话持久化与撤销：`services/workbench/repository.py`、`services/workbench/upload_repository.py`、`services/workbench/undo_repository.py`、`services/workbench/commands.py`、`services/workbench/command_worker.py`、`contracts/workbench-command-v1.schema.json`、`skills/workbench-command/SKILL.md`。
- 验证：`tests/frontend_unified_send.test.mjs`、`tests/test_workbench_unified_upload.py`；并运行既有 `tests/test_workbench_message_admission.py`。

## checks

- Node hook harness：PASS，覆盖附件 only、附件+文字、文本 only、失败保留与同幂等键重试。
- `.venv/bin/python -m unittest tests.test_workbench_unified_upload tests.test_workbench_message_admission -v`：PASS，8 tests；所有数据库连接均由 fake 连接或 `psycopg.connect` 拒绝器隔离。
- `npm run build`：PASS（TypeScript 与 Vite production build）。
- 自有维护文件行数：均不超过 200。
- 浏览器、真实 API/worker、数据库、迁移、模型解析均未执行；本报告不是页面或业务验收。

## reload and no-cost Astra method

- 需要重载 API 以加载上传 DTO/路由，并重载 worker 以加载新的结构解析终态消息和撤销路由。无 schema 迁移。
- Astra 可用隔离的浏览器测试 profile 与合成小 PDF，通过 Playwright/CDP route interception 模拟会话读取、一次 `uploads` 请求和 queued/completed 或 failed 响应；验证窄屏/桌面附件-only、文字+附件、失败保留、同一次发送没有 `/messages` 请求。拦截所有 `/v1/**` 网络请求，不连本机 3002 API、不使用当前用户会话或已选附件，也不触发 Hermes/计费。真实 API/worker 端到端解析仍保持未验。

## pending / decisions / failed_approaches / evidence_refs

- bug_ids: [BUG-20261010-005] — 上传消息附件对象与会话读取合同修复见 `attachments-contract.md`。
- pending：Astra 按无计费方法完成桌面与窄屏实际浏览器验收；真实 worker 与 Hermes 解析未验证。
- decisions：保持 DEV-09 和 FEAT-CONVERSATIONAL-WORKBENCH 为 IN_PROGRESS；没有发布、预算变更或模型/数据库调用授权。
- failed_approaches：首次新后端测试发现测试 fake 把 advisory-lock 查询误当数据行；修正 fake 后重跑通过。`.venv/bin/pytest` 不存在，改用项目已有 unittest 运行器。
- evidence_refs：`change-impact.md`、`unified-send-checks.txt`、`../ui-handoff.md`。
