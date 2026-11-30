# 排队诊断与同任务恢复

只读初态：d7135268-3287-4946-9d26-339aa4ba2b20，QUEUED/v1，created 09:38:42Z，无started/run；唯一pending outbox107 dispatch:1未投递，RUNNING0。Rabbit generation ready0/unacked0/consumers0。local.worker/local.scheduler均未注册，旧pid已退出；API/Web仍运行。因此等待发生在后台投递之前，不是模型持续分析。

原plist RunAtLoad=true、KeepAlive=false。worker末段有Warm shutdown；scheduler日志mtime陈旧，不能把旧ImportError作为本次根因；现有证据不能确认谁移除了服务注册。

根授权后启动前再次确认上述安全前提，bootstrap两个既有plist，未改DB/新建job/手动重发。原outbox107于09:51:51Z正常投递；同job started09:51:51Z，六页预处理完成，09:52:26Z进入parsing后转RECONCILING/HERMES_UPSTREAM_RESULT_UNKNOWN，usage unknown、run_ids空、received_chars0。未知未重发。消费者恢复为1、ready/unacked0；旧4条未知任务未人工改写。

投影：严格taskID+kind绑定；新增kind/message_id及安全created_at/started_at/deadline_utc，保留updated_at和内容无关feedback计数。QUEUED不补started_at或百分比，UNKNOWN/TIMED_OUT/未知状态映射RECONCILING而非FAILED。未返回原文、输出或用量正文。

backend-tests.log：18项定向PASS；code-lines.log：0维护文件超过200行。新UI由其他owner处理，本报告不签APP-E2E。初次只读SQL误查outbox不存在created_at列未写入任何状态，改用真实id/event_type/dispatched_at完成取证。

代码：services/workbench/structure_feedback.py；tests/test_template_task_progress_projection.py。运行态原证据：runtime-before/process-before/log-classifications/launchd-config-safe/service-bootstrap/runtime-after/reconciliation-safe.json。根确认本轮不改plist重拉策略或dirty runtime工具。正常启动需同时注册local.worker及local.scheduler；KeepAlive无法修复显式bootout/未注册，停止来源仍未知，不宣称持久修复。

## 后续只读准入定位

原job deadline_utc=09:50:42.676Z；实际worker started09:51:51.210Z，parsing09:52:26.769Z。现锁定http_runner.execute_stage在构建body/POST之前检查deadline，过期返回TIMED_OUT/DEADLINE_EXPIRED_BEFORE_ADMISSION；budget_receipt.attach无受信receipt时将此结果泛化UNKNOWN。因此现有保存时间与代码路径表明本地截止时间已过是直接阻塞，而非已证401。未把该推断写回旧状态或声明零费用。

同parser8645认证GET旧成功5739858e所绑定run返回200，模型gpt-6.1-sol，未知run只读GET404；当前host配置parser8645、author8644、provider custom:totokens，worker原plist只覆盖PATH，运行器加载同项目.env。未读取输出网关密钥/正文。

受信budget dispatch-evidence GET200（task_ref+since，服务端合同只接受这两个查询字段，返回绑定按预期role/model核对），verdict=NO_ADMISSION_PROOF；无bound receipt/negative admission，原key在native idempotency只读索引无匹配。absence不构成未发送或0费证明，未改变unknown。后续恢复若需要新截止时间/重新尝试须另由root明确受限方案，不在此诊断中实施。

证据admission-safe.json/gateway-auth-safe.json/deadline-safe.json/native-idempotency-safe.json/routing-safe.json。无新POST、env修改或服务重启。

## 新任务时限修复（离线）

新普通structure任务在worker开始时冻结原总deadline，将单call阶段deadline设为min(原总deadline, started_at+预处理300s+单call360s+收尾60s)。排队不再从created缩掉处理窗口；不延长总bound、不增加调用数；semantic_rebind原规则保持。全局/阶段已过期时模型前明确失败。original_deadline_utc保留原入worker上界。

receipt仅对内部TIMED_OUT + 精确DEADLINE_EXPIRED_BEFORE_ADMISSION + 空payload/usage/providerIDs + 合法且已过的request deadline保留明确FAILED/HERMES_DEADLINE_EXPIRED_BEFORE_ADMISSION。没有填零tokens/金额；网络超时、任何正向线索、其他未知仍原RECONCILING规则。

deadline-final-tests.log：45PASS，包含真实http_runner到receipt链零POST、长排队仍在总bound可准入、原bound已过零调用、阶段不倒退/不超bound、semantic保持、UNKNOWN与已有负向准入边界。新helper及相关维护文件均≤200行。旧unknown测试夹具只将deadline改未来以继续测试其原本“已准入但receipt未知”行为，未弱化未知断言。

当前d713未被修正/重新投递。原始本地code已被历史泛化丢失，只能提交特定时间证据重建方案供root审查；不得将历史absence当作已有原始noPOST证据。未重启服务或写实时DB。

## d713显式closeout模拟（尚未执行）

closeout-audit-dryrun.json与closeout-dryrun.json记录纯校验PASS。仅硬绑定当前事件job/session/template/source SHA与revision、job v7/session v2、planned_calls1、开始时间晚于持久call deadline。拒任何run/usage/providerID/output/partial/activity/原生终态事件，包括hermes_output_valid=false。审计同时绑定task_ref/role/model、固定未改runner SHA及早于启动mtime、首次唯一QUEUED/outbox107/消费者0/旧PID已死证据。

分类严格inferred_from_trusted_control_flow；original_code_recovered=false，保留原错误、原deadline与usage_status unknown，cost_known=false，不造NEVER_DISPATCHED回执或零费用。来源是可信时序+固定代码在任何POST前的期限guard；账本与native索引absence仅作旁证。旧worker改deadline的历史源码由本轮修前工具输出佐证，审计未冒充存在旧源码快照哈希。

官方repository helper在同一事务锁job/session/source/outbox，重新验证完整快照CAS与无结果；拟只更新同job FAILED+安全诊断及同task会话投影，保留历史，不插入outbox。没有API入口或自动poll入口。49项离线总回归PASS；额外收紧空原生事件/精确role绑定后closeout4项再PASS。实时数据库未写，等待budget独立review与root明确执行授权。

## 已审精确CAS执行

budget独立review通过、root明确授权后，仅执行一次apply-reviewed-closeout.py。执行前强制当前完整job/session/source哈希匹配已审dryrun；没有刷新expected或放宽v7/session2。事务成功后同job=FAILED/v8，同session=v3/task FAILED，code=HERMES_LOCAL_PARSE_PHASE_EXPIRED。

closeout-applied.json只读回查：usage_status仍unknown；原error/deadline/usage/run关联不变；source SHA及revision不变；同outbox107仍唯一且内容不变，results0；其余旧4条RECONCILING完整快照哈希不变。无模型调用、新outbox、自动重试或期限延长。审计继续标inferred_from_trusted_control_flow，不声称恢复了原始错误码/获得NEVER_DISPATCHED回执/零费用。
