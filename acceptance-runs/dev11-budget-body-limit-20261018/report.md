# DEV-11 本地预算代理请求体上限调整

2026-10-18，用户明确要求“本地预算代理给我开到200MB”。本次为配置变更，保留现有未提交修改。

## 影响与决定
- tools/live_budget_ledger.py：MAX_BODY_BYTES 从200,000改为200,000,000字节（十进制200 MB）。
- 该常量同时供HTTP Content-Length、原始JSON及补充schema后的请求体检查使用。
- 无数据库迁移、费用额度变更、模型调用或未知任务重发；仅重启原budget-proxy容器，保留挂载与账本。
- 重启前账本没有RESERVED在途记录，已有UNKNOWN保留。
- 恢复方式：还原该常量并重启相同容器。其他链路大小限制与模型上下文上限未调整。

## 验证
- boundaries.json：隔离prepare测试实际210,156及200,000,000字节通过；200,000,001字节返回413。仅mock schema规范化，不调用上游、不记账。
- live-http.json：重启后的实际HTTP入口接收210,156字节后返回401（测试未带鉴权，说明不再被旧200KB上限拦截）；200,000,001字节Content-Length返回413，无需发送大包。
- tools/live_budget_ledger.py共124行，符合200行限制。
- 旧test_live_budget_proxy测试加载失败：测试引用已不存在的RUN_NAME导出；未改动该既有问题，也未声称全套通过。
- project_memory finish DEV-11仍FAIL：既有交接覆盖不足、快照过期、Bug检索时间过期。整体出卷任务仍IN_PROGRESS，未声明产品验收。

## 待办
继续单独处理原结构修复任务对账与页面出卷验收；本次仅确认本地预算代理200 MB上限生效。
