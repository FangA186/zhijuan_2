# DEV-11 显式放弃旧业务并授权新语义校正

日期：2026-10-20。范围：ADR-036对应后端与离线回归；当前结论OFFLINE_PASS。

## 正常入口与安全边界

- 新增老师专用`POST /v1/workbench/sessions/{id}/semantic-rebind-retry`。严格JSON仅接受`previous_job_id`和布尔`authorize_new_call=true`，要求当前`If-Match`和新的`Idempotency-Key`；重复同请求返回原新job，不产生第二个outbox。
- snapshot顶层`semantic_retry`只在当前单run语义校正、当前会话版本/任务/source revision/frozen一致，并经2秒上限的可信原生GET确认同run/model明确failed、非partial/interrupted、无output/usage/持久候选/输出进度时返回eligible=true。pending/不明/错误一律false；无会话写入和模型调用。
- POST重新GET旧run，随后事务锁模板/幂等键/会话/原件/所有同模板任务，复核完整旧job snapshot、source revision/frozen与session版本并CAS。仅该明确授权的旧业务被stop_requested并链接superseded_by；旧status=RECONCILING、旧run、error、usage及预算账本UNKNOWN保留。新job独立ID、request ref与outbox。
- 普通语义校正准入只豁免具有完整受信单run失败证据、同session/template、双向后继引用及明确新调用授权的旧semantic祖先。单一superseded标记、无后继记录、其他活动/UNKNOWN均继续阻断。新尝试失败后未来正常校正不会被已审计旧祖先永久卡住。
- 已放弃旧业务的显式对账仍可GET并记录可信usage到旧job；业务终态与费用金额不据此默认确定，`cost_reconciliation=pending_unknown`保留。普通自动poll不重发旧run。
- 迟到结果不改当前会话：旧success/fail/UNKNOWN/异常、缺原件、failure初查与CAS间被supersede均受保护；worker与对账的状态写入拒绝覆盖superseded业务。`fail_task(expected_task_id)`只允许匹配原task的失败投影，防止新任务被旧失败污染。

## 验证

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_semantic_retry tests.test_semantic_retry_boundaries tests.test_semantic_rebind_flow tests.test_workbench_structure_unknown tests.test_semantic_terminal tests.test_semantic_terminal_repository tests.test_template_parse_reconciliation -v
.venv/bin/python tools/check_code_lines.py
```

42项PASS、无跳过；日志`tests.log`。全仓维护文件200行门禁PASS。

新增覆盖：严格授权/版本/幂等；可信native failed证明；pending/partial/model/run/output/usage不匹配；其他活跃/未知任务；冻结源/会话/job并发冲突；旧状态/费用/错误/run不改；旧祖先反指/授权缺失；原子新outbox；可信eligibility；in-flight晚到success/fail/UNKNOWN/异常；failure竞态；显式cost-only只旧job记录usage。

独立预算审查指出的迟到fail_task污染及superseded费用对账被短路两项P1均已修复，并有专项回归。旧source过期测试补全真实job_id和latest fixture，原source不匹配断言保留，未放宽生产校验。

## 未测与后续

- 本代理未发模型、重载服务、写实时数据库或操作浏览器；PostgreSQL事务测试使用离线fake repository，真实API/事务与老师桌面/窄屏入口需root本轮实测，不能用本报告代替APP-E2E或学生卷验收。
- 前端由并行代理维护；Bug/Notion/账本/ADR及运行部署由root整合。本报告不登记最终产品完成。
- 历史UNKNOWN预算1025不得补造零费用或改终态。新尝试是当前老师动作明确授权的独立业务，不能复用或重放旧f35 run。
