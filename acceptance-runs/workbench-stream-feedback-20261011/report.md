# DEV-09：Responses 截断终态与结构解析进度反馈

日期：2026-10-12。本轮只修复父代理提供的当前v8安全诊断所指两项后端根因；没有读取原卷、私有推理或真实模型输出，没有访问数据库或重跑任务。

## Responses 终态与用量

- 现场元数据指向 session `e20db5f3-f312-5238-8e12-7565759cca9d` 的 job `a99ca650-f1fb-4a3a-ab3c-90b869511b4b` / native run `run_e59fae0863fd4bb292e656224f4084dd`：Hermes报告completed/partial=false但最终JSON在L1C18260附近截断；对应receipt为UNKNOWN，HTTP 200但没有usage。上游具体哪层超时没有证据，本报告不推断。
- 根因是锁定Hermes的`_CodexResponseAssembler.result`把有partial output的EOF按默认completed status返回。项目overlay现在只在固定`ZHIJUAN_DISABLE_MODEL_REPLAY=1`的Responses运行环境中要求实际provider terminal frame；真实failed/incomplete仍按其终态返回。严格source hash/patch anchors继续基于原f925b017，不改vendor。
- relay现在刷新EOF未闭合的最后SSE frame；`[DONE]`在真实completed之后正常终止，没有completed终态时账本仍记UNKNOWN。结构运行时以task_ref/role/model绑定的只读receipt裁决结果；有界读取处理短暂RESERVED竞态，UNKNOWN覆盖native伪completed或JSON错误，receipt没有可信usage时不会把Hermes全0当已知用量，UNKNOWN receipt已有真实可信usage时保留。
- 结构对账维持现有RECONCILING/只读GET策略，并遵守auto_poll关闭和next_poll；既有grace终止不延长。历史v8本轮不由本任务改写状态或重发模型。

## 工作台反馈

- worker写入固定阶段摘要、原卷页数、只计消息delta的接收字符数、末次输出时间和校验后的结构计数；不写模型文本、答案或推理。run.result全文不作为反馈计数。
- API只投影session当前job ID对应的受限字段；active progress为null，避免硬编码0。SSE变化标记包含feedback更新时间/字符计数，确保任务版本未变时仍刷新。
- 沿用前端已定TaskFeedback协议，没有修改UI。本报告不代表页面实测或整卷业务验收。

## 验证与部署边界

执行：

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest \
  tests.test_hermes_model_replay_overlay \
  tests.test_hermes_model_terminal_overlay \
  tests.test_live_budget_responses_eof \
  tests.test_live_budget_responses_contract \
  tests.test_workbench_structure_unknown \
  tests.test_template_parse_reconciliation.TemplateReconciliationTests.test_native_failure_without_usage_reads_exact_budget_receipt \
  tests.test_template_parse_reconciliation.TemplateReconciliationTests.test_receipt_for_different_model_or_task_is_not_used
```

20项fake检查通过；覆盖无终态partial EOF、单POST、真实typed terminal、flag关闭的原有行为、SSE末帧/DONE、receipt绑定/状态/用量和完整worker事件到reconcile路径。`.venv/bin/python tools/check_code_lines.py`报告0个维护文件超过200行，`git diff --check`通过。测试禁用dotenv、设置空DATABASE_URL，所有外部调用均fake。

待父代理基于 `zhijuan-hermes:20261010-f925b017` 应用 `infra/hermes-solver/apply_gpt_responses_no_replay.py`，设置现有禁重放环境开关，并部署修改后的relay/API源码；随后进行本次限定运行核对及Astra复审。proxy没有新增容器模块或依赖；仍使用`tools/live_budget_stream.py`与`tools/live_budget_responses.py`。本报告没有完成镜像构建、运行验收、浏览器验收或业务质量验收。

## 已部署与用户授权的唯一真实解析

Sol界面阶段先完成，Luna后端阶段后完成；Astra初次发现结构SSE订阅未启用与回执重复累计，两项均由Luna最小修复、重启API/worker并复核关闭。真实桌面和375×667反馈卡/诊断/只读刷新通过。

用户随后明确允许当前5图最多1次真实解析、不生成整卷。父代理核对文件与既有上传一致后只提交1次admission，未自动重发。新job 5a5724e8-5595-47bf-a250-ba69ac8948e7在约78秒内COMPLETED，session v10。Chrome首次刷新绑定新task后无需再刷新，计数从0→16390，最终18397；API观测完整预处理/AI解析/校验/空白文件/完成阶段。结构6大题76小题120分、9项unresolved；新空白PDF和DOCX各HTTP200。ledger888仅1条SUCCEEDED，真实9530输入+9836输出=19366tokens，usage_runs仅一条可信task_ref记录。详见live-admission/live-observations/live-result.json。

本次原始v8残缺响应未被修补为成功；保留FAILED、原成果和未知用量，仅更正安全诊断。一次新解析成功不保证外部中转永不再断流，也不代替整卷生成/学科正确性验收。
