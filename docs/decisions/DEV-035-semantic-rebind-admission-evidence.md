# DEV-035：语义重绑的准入证据与业务失败对账

状态：实施中，最终产品验收待独立会话。
提出日期：2026-10-20；任务：DEV-11。
批准依据：用户本会话要求继续开发、启动三个 gpt-6.1-sol 子代理；此前明确允许持续 GPT 修复和不限费用，同时保留旧 UNKNOWN、不得重发旧 run。用户将另开会话验收，本文不代替签收。

## 背景和证据

原语义任务 `6dead88a-93fb-4a0e-a452-0250d996c0f3` 的可信原生 GET 返回 failed、completed=false、partial=false、无输出和用量，错误为本地 `HTTP 503: {"error":"strict_schema_unavailable"}`。预算预检发生在 reserve 之前，历史上没有负向准入记录。缺少预算回执使业务任务一直 RECONCILING，并阻塞新任务。

2026-10-20现场再次核对该原生结果、费用 unknown、账本无 RESERVED。容器 schema 平铺导入已在前一会话修复。现场快照及后续实施证据归档于 `acceptance-runs/dev11-development-continuation-20261020/`。

## 选择与边界

1. 新请求由预算代理在认证后持久化单次准入 fence，绑定 task_ref、role、model、请求摘要。预检拒绝才产生 REJECTED；同步和流式实际联网前必须持久化 DISPATCH_INTENT。重复 task_ref 拒绝，不自动重发。
2. 无记录不是未派发证明；`budget.calls == reservation rows` 也不能证明历史没有删除、遗漏或未归属。任何正向回执、未绑定歧义或部署覆盖不明确，均不得判断 NEVER_DISPATCHED。
3. 历史任务不得补造 fence 或负向回执。允许将“业务已经失败”和“费用尚未核对”分别记录，方式沿用项目已有业务取消后保留 unattributed 费用的原则。
4. 历史业务失败恢复仅限显式 force 对账、单次调用的 semantic_rebind：重新 GET 相同持久 run，严格验证原生 failed、无部分/完整输出、无用量和精确本地 schema 拒绝错误；再在事务中核对 job版本、session/task、源版本与冻结摘要。任何条件缺失均保留 RECONCILING。
5. 恢复只结束业务任务为 FAILED，保留原始 run、error、usage_status=unknown，并单独记录 cost_reconciliation=pending_unknown 和受信 GET 证据。它不声称零费用、不伪造预算回执、不修改旧模型结果，也不自动发起新调用。
6. 原有活动任务准入闸不放宽；旧任务通过受限正常对账结束后，用户已授权的新页面操作才创建全新 task_ref/run。普通 parser、author、网络未知、取消、超时、部分输出继续原策略。

## 数据、权限与兼容

预算 SQLite 增加独立准入表，不修改或清零既有 reservations/budget；只读内部证据接口沿用服务令牌认证。磁盘写入权限仍为信任边界，不宣称是不可篡改审计日志。公开投影不得包含提示词、题面、答案、密钥或推理。

历史业务恢复增加 job 安全元数据字段，不迁移或覆写历史产物；冻结状态/CAS不通过就不写业务终态。页面继续按真实 job 动态投影状态，避免轮询递增 session version 干扰冻结。

## 部署与恢复

预算代理仅用既有 replace 机制保留环境、网络别名、全部原挂载，添加必要只读 helper 挂载。部署前确认无 RESERVED 和真实执行中的任务；不裸跑 Compose，不动无关服务。API/worker仅在确认空闲后载入新代码。

部署失败时保留旧容器及账本，通过旧配置恢复；不得删除新账本记录或使已持久 fence 消失。历史任务恢复无自动回滚；原 run 和费用未知始终保留可追溯。

## 必须验证

- 新权威拒绝、无证明、存在正向回执、任意未绑定歧义、重复/并发、持久化失败、覆盖前历史执行以及同步/流式联网前持久证据。
- 旧任务显式受限业务恢复正例；run/source/session/version不符、非精确错误、任意输出或用量、普通UNKNOWN、自动对账均不得被终结。
- 正常网页按钮、任务状态、刷新及新任务幂等行为；学生公开输入、冻结、原子闭包和答案排除不变。
- 最终视觉验收由用户另开会话执行；本决策维护者不单独签署任何安全绕过或90%产品通过。
