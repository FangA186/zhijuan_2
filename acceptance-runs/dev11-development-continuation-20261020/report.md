# DEV-11 开发续接与知卷模型切换

日期：2026-10-20；仓库HEAD 5dca92db，存在大量原有未提交/未跟踪修改，本轮没有提交、推送或清理。
用户要求三个gpt-6.1-sol开发子代理推进，最终验收另开会话；随后明确知卷网页实际生成模型改为gpt-6.1-sol，开发代理配置不变。

## 当前结果

- 三个开发代理分别完成预算负向准入、adapter/业务对账、语义链/编号提示修复，并交叉审查。核心实现与离线证据已落盘。
- 旧6dead88a经正常显式GET对账结束业务FAILED，原run/error/usage_status unknown保留，cost_reconciliation=pending_unknown。不伪造负向回执或零费用，不重发原run。
- 确认无QUEUED/RUNNING、无未投递outbox、预算RESERVED=0后，保留原环境/网络/挂载/账本，替换budget/author/parser/solver/entry五个既有容器；既有API/worker/scheduler载入新本地模型配置。
- API health.hermes.model_id、budget/models、容器配置均gpt-6.1-sol。前端旧硬编码GPT-5.6标记改为通用知卷引擎，避免误标历史和新消息。
- 真实微型Hermes连通性调用成功：run_6ffd53d8993f4a9a997f482fff52d650，completed=true，partial=false，严格JSON诊断回复有效。账本1026记录provider_model=gpt-6.1-sol、719输入+25输出=744tokens。这是连通性诊断，不是出卷结果，也不按时间将未绑定回执强行归给其他任务。
- 真实网页点击校正材料与表格绑定，新job f35c77ff-752f-434f-be3a-5b18ecdf3e75 / run_ddb0628c2f764f15bd001db6faa7efd6请求gpt-6.1-sol。约41秒后预算SSE解析ValueError，native failed且无terminal，任务RECONCILING，预算1025 UNKNOWN/usage null；未重发。v2尚未采纳，旧样卷仍为当前可查看结果。

## 实现与直接验证

| 范围 | 改变及结果 | 证据 |
| --- | --- | --- |
| 准入证据 | 同旧预算库持久单次fence，派发前DISPATCH_INTENT；absence/旧记录/重复/正向/未绑定/覆盖前历史均不得伪造未派发；41项当前离线测试PASS | ../dev11-budget-negative-20261020/report.md、targeted.log |
| adapter/业务对账 | 严格负向证据消费；历史仅精确schema拒绝、单run单call、显式force、完整source/session/task/CAS才结束业务，费用未知；49项离线PASS | ../dev11-reconcile-negative-20261020/reconciliation-report.md、reconciliation-tests.log |
| 编号提示 | prompt源编号识别复用受信MAIN/SUB，修前3项FAIL，修后及直接调用方11项PASS | ../dev11-semantic-continuation-20261020/report.md |
| 构建/行数 | 前端build PASS；维护代码行数门禁0超限 | build.log；各子代理line-check日志 |
| 真实运行 | 正常对账旧任务、模型新配置、微型调用均已验证；大语义调用未成功 | historical-business-closeout.json、model-switch.json、model61-connectivity.json、new-calls-budget.json |
| 网页 | 教师真实打开原会话，原阻塞解除后重绑按钮enabled，点击一次，新任务创建，页面模型旧标记移除 | semantic-start.png、新任务JSON |

测试集有重叠，不能相加宣传总覆盖率。前期旧DeepSeek fixture回归失败日志保留；已迁移与现行GPT路径直接相关fixtures，未为过关放宽生产校验。

## 响应流后续修复

新大请求暴露旧encode遇非法帧立即抛错，预算丢失后续可能存在的terminal/usage。新增受限协议诊断与drain；坏帧后不可再向Hermes发送成功正文，若随后有真实终态则保留usage并INVALID_OUTPUT，EOF仍UNKNOWN。错误、未知事件和所有嵌套response先过滤，私有推理及原始错误正文不得转发。

该修复的最终离线、交叉审查及部署证据另附SSE报告；不能反推已丢失的1025用量，也不使旧UNKNOWN变已知。无新模型请求来冒充原run恢复。

## 符合、偏离与未测

符合：Hermes唯一入口、GPT现有中转、源hash/manifest/原子闭包不放宽、学生卷不生成答案、不旁路真实后端、不修改旧模型结果、不重放旧run。旧费用未知记录和样卷保留。

未完成：v2真实严格采纳、重新规划生成学生Word/PDF、逐页版式与教学语义验收、90%目标；用户明确最终验收另开会话。本报告只记录开发/运行核查，不签APP-E2E或视觉PASS。此次未重复桌面/390px专项，用户此前免测；没有发起答案/盲解、支付或发布。

外部阻塞：新语义任务f35c77ff的上游响应/费用未知且没有provider response ID，不能从本机推断调用未发生或零费用，也不能凭新的代码为旧调用补造回执。按既有规则保留RECONCILING，对账完成前不自动再提交该出卷链路。

## 关联

- 决策：docs/decisions/DEV-035-semantic-rebind-admission-evidence.md；DEV-030末节记录模型切换。
- BUG-20261020-004业务阻塞修复及BUG-20261020-002视觉未完成分别记录；Notion已逐页更新/创建并回读，具体同步指纹由bug_memory登记。
- 样卷：deliverables/hermes-student-demo-20261020/三年级语文学生卷_效果样卷.docx及.pdf，仍是此前v1真实产物，不能称v2成卷。
- 接手资料：docs/plans/2026-10-20-dev11-semantic-v2-codex-handoff.md与本报告；本报告的新事实优先于旧交接快照。

## 最终开发收尾增量

SSE修复59项离线PASS，独立复核18项PASS（重叠，不相加）；具体见../dev11-sse-diagnostics-20261020/report.md。预算单容器已保留6.1及全部旧挂载重建，新增sse/public_response两只读helper；容器内合成坏帧后真实形状terminal确认安全错误、无成功下传、usage可读取，schema/model正常。未新增真实模型调用验证该大请求，原1025未知未变。用户随后要求先确认模型再页面测试，已只GET核对既有真实744tokens成功run并记录model-first-verification.json，没有继续反复点击。
