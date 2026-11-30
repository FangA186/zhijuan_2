# Reservation 869 独立对账意见

结论：**证据足以将供应商结果登记为已知 `TRUNCATED_OUTPUT`，保留任务 FAILED，并补记真实已报告用量；不支持登记成功，不支持自动重发。**

Astra本轮直接读取了预算代理容器日志、验收专库只读事务中的job快照，以及原生Hermes GET状态。没有读取/保存模型output或私有推理，没有修改账本。

## 直接证据

- 代理日志 `stream_contract_error` 精确记录 reservation=869、provider_request_id=`901865b9-fe24-4084-b1a0-a9ff81c1bc88`、model=`deepseek-flash`、finish_reason=`length`、code=`incomplete_output`。
- 同一诊断事件保留实际usage：prompt_tokens=9049、completion_tokens=4096、total_tokens=13145，cache_hit=384、cache_miss=8665。9049+4096=13145。不是按输出字符估算；argument_characters=9902仅作诊断。
- 持久job `fb1d3498-dc50-42d1-8488-344d803df0dd` 指向原生 `run_b906fb8a3cd84a498ae5240a61453764`，任务仍FAILED/HERMES_FAILED，现有usage_status=unknown。
- 独立原生GET返回同一run_id、HTTP200、status=failed、completed=false、partial=false、usage=null、error=`provider_stream_incomplete`。原生状态不证明结构化输出有效；它与代理失败证据一致。
- root安全账本快照记录869当前UNKNOWN、HTTP200与上述provider ID/usage/finish_reason。这里账本字段来源是root保存的安全快照；Astra没有自行读取或修改账本文件。

## 判定依据与边界

`finish_reason=length`已经是供应商明确给出的输出长度截断终态；同一请求的真实用量也已到达。旧路径在处理该终态时提前抛错，未读到`[DONE]`，造成传输层UNKNOWN。缺少后续DONE不应抹掉已观察到的供应商截断与用量事实。

因此可把869从“调用结果未知”对账为“已知失败且已报告用量”的TRUNCATED_OUTPUT。任务的JSON/业务输出没有成功证据，继续保留FAILED；原生usage=null应说明由代理供应商终态补齐，不能声称Hermes原生已报告用量。HTTP200本身也不代表解析成功。

原生run与reservation的关联依据是持久job运行引用、该次单调用窗口和root保存的对账快照；代理日志本身没有run_id，不应声称它提供了额外的跨层签名绑定。

这份意见不推导货币金额；按既有受信账本价格规则结算并保留原UNKNOWN→已对账的审计事件。后续提高输出上限只能用于另一次明确发起的调用，不能覆盖869或静默重复计费。

证据：`provider-truncation-evidence.json`、`native-truncation-state.json`、`truncation-independent-initial.json`，及上级`live-primary-compact-truncated.json`。
