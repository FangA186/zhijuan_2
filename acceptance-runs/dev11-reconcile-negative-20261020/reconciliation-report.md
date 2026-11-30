# DEV-11 对账边界与业务终态离线回归

日期：2026-10-20。范围：adapter预算证据消费、结构任务显式GET对账、公开任务投影。
结论：OFFLINE_PASS；没有执行真实模型、服务重启或数据库写入；浏览器未验证，不代表最终学生卷验收。

## 实现与不变量

- `budget_receipt.py` 不再把calls与reservation行数相等或receipt缺失当作从未派发证据。只有精确404后才读取受信proxy admission-fence-v1，要求单条REJECTED/NOT_DISPATCHED，task_ref/role/model/fence/request摘要完全匹配、正向与歧义回执为空、coverage<=run since<=rejection created<=checked时间窗；已有native usage/provider请求ID不允许折叠。历史无fence仍UNKNOWN，不制造零费用。
- 历史语义校正业务终态与费用终态分离。仅显式force，单call、原run的可信GET精确failed/HTTP503 strict_schema_unavailable，无原生输出/usage或持久候选/反馈字符，模型与语义角色完全一致才进入专用事务。事务锁住会话、原件和任务，复核原件revision、冻结manifest、session version/task ID、完整job snapshot和version CAS。仅业务FAILED，保留原error/error_code、原run、usage/status；另存GET来源/时间及`cost_reconciliation=pending_unknown`，不写预算账本。
- 自动poll、其他role、普通UNKNOWN/其他503、并发版本变化、已有输出、费用或provider线索保持原保守行为。未修改semantic rebind admission闸门。
- `snapshot.py` 原已有从generation job动态投影，因此没有因raw session.task=QUEUED而写会话版本。`project_template_task`增加任务version/安全updated_at，真实RECONCILING可追溯；不改变冻结session version。
- 为遵守200行，文档mapping与结构对账按职责拆分：原reconciliation模块保留`_reconcile_structure`导入兼容入口。

## 验证

命令：

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_semantic_terminal_repository tests.test_template_parse_reconciliation tests.test_budget_receipt_never_dispatched tests.test_budget_fence_boundaries tests.test_semantic_terminal tests.test_live_budget_receipts tests.test_workbench_structure_unknown tests.test_semantic_rebind_flow -v
.venv/bin/python tools/check_code_lines.py
```

49项PASS，无跳过；见`reconciliation-tests.log`。200行门禁PASS。

新增覆盖：伪造absence/integrity、跨task/model/role、重复拒绝、错误时间窗、机制前历史run重放、正向/歧义receipt、错误receiptHTTP响应、未知native/非白名单错误/已有输出/非force/多call、source/session/frozen变化、CAS失败/并发job变化/网络失败、会话只读投影。

初次拓宽回归失败保留于`legacy-regression-failures.log`。旧测试期待native usage绕过预算回执、patch旧worker模块位置、deepseek模型fixtures与现有GPT策略不符。已改为验证无receipt仍UNKNOWN，patch真实worker调用方并隔离无关scheduler工作；预算代理负责者迁移现行model/marker fixtures。没有降低生产准入规则换绿灯。

## 未测与交付边界

- PostgreSQL事务以离线fake repository测试验证SQL路径/CAS，未执行真实数据库integration或迁移。
- 无真实GET、无历史任务状态变更；由root审核决策后通过正常显式对账处理。原5.6 native run与新6.1模型不匹配仍拒绝此业务关闭路径，不放宽检查。
- 无浏览器实测、模型/重绑调用、学生卷输出或视觉签收。
