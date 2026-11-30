# DEV-09 统一发送影响记录

任务 ID / 功能 ID：DEV-09 / FEAT-CONVERSATIONAL-WORKBENCH
实际分支、HEAD、未提交修改：main / `5dca92dbc0623998aae37f8bffeb4d013e104879` / 现场包含大量其他未提交和未跟踪内容；本次未暂存、提交、推送或清理。
本次要改变的用户行为：有附件时点唯一发送即在同一请求携带附件和可选要求并入队一次结构解析；解析完成/失败后展示真实后端回复。撤销经明确文本命令进入原安全撤销服务。
本次明确不改变的行为：无附件继续原文本对话；不开放审批、发布或新增预算；未知解析结果不重发。

## 实际影响

- 直接文件见 `development-handoff.md` 文件清单；调用链是 composer → `useConversation.send()` → `ApiWorkbench.uploadWorkbenchFiles()` → `/sessions/{id}/uploads` → `upload_structure()` → template transaction/outbox → structure worker/reconciliation → workbench messages。
- 共享上传 DTO 只新增可选 `text`，旧空文本请求的哈希形状维持不变；command schema 新增 `undo`。无数据库迁移。API 与 worker 需重载。
- 受保护不变量：解析仍走 Hermes 隔离结构 parser；一次请求仅创建一个解析 job；消息、原件、版本和 outbox 原子提交；成功/失败按持久终态回复；RECONCILING 不报告成功；用户要求保留在会话供后续命令读取。生成/审批/发布仍受原明确意图与服务端权限规则约束。
- 需要回归：附件-only、文字+附件、文本-only、失败输入保留和幂等重试、上传 admission 的实际任务状态、解析终态消息、明确撤销。

## 验证计划与执行结果

| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| Hook 发送路径 | 检查一个请求、文字/附件组合、失败保留和重试键 | `node tests/frontend_unified_send.test.mjs` / Node | PASS | `unified-send-checks.txt` |
| API/事务终态 | 检查旧请求兼容、文字哈希、关联消息、成功/失败回复及真实 job 状态 | `.venv/bin/python -m unittest tests.test_workbench_unified_upload tests.test_workbench_message_admission -v` | PASS，8 tests，fake DB only | `unified-send-checks.txt` |
| 前端构建 | 检查 TypeScript 与生产包 | `npm run build` / TS、Vite | PASS | `unified-send-checks.txt` |
| 浏览器、真实数据库、worker、Hermes | 分别证明可见操作和真实解析 | 本阶段未执行 | NOT_RUN | 留给 Astra；见 `development-handoff.md` |

## 决策与恢复

授权来源：用户明确要求统一发送上传解析；撤销仅连接已存在的撤销服务。失败后的恢复方式：上传解析失败保留原件和文字，可读状态后重新选择操作；未知仍需只读对账。没有修改生产或真实数据库；Astra 使用合成 PDF 与网络拦截，不触碰当前页面选中文件。
