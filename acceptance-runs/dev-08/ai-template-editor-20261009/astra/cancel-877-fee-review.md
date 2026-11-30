# A10 真实取消与 reservation 877 费用边界

业务取消已独立通过：真实RUNNING/parsing时点击取消，经RECONCILING到CANCELLED；原生run_cce6c18aa79a42b08bb7abcb55184f8e为cancelled，草稿仍v1，无输出应用，无自动重发。

费用侧原记录未闭环。Astra从保留的旧代理容器 `zhijuan-workflow-20260922-live-budget-proxy-1-before-parser-10b061` 直接读取安全诊断，并只读URI账本复核：reservation877/provider_request_id `5d8a19cc-d134-4d26-82e1-4c9d5fa27a9a` 已有finish_reason=tool_calls、stream_done=true、content_json_valid=true，真实用量3959+1349=5308。随后向已取消客户端写响应时发生BrokenPipeError，旧代码将其降为UNKNOWN。

因此这是“供应商完成且用量已报告、客户端已取消”的边界，不是免费调用，也不能重新发起同一计费请求。可以根据受信审计补记provider用量，但不得把业务CANCELLED改成COMPLETED或应用迟到输出。当前账本877仍UNKNOWN，旧对账待root审定；Astra没有修改账本。

新的BUG037逻辑与部署不能追溯冒充本次旧运行已修复。当前A10记为业务取消PASS、费用边界初FAIL/旧对账待完成。证据：`real-cancel-native-db.json`、`cancel-877-provider-evidence.json`、`cancel-877-ledger-readonly.json`。全部只读元数据，不包含模型正文或推理。
