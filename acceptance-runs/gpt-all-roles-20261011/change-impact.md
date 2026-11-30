任务 / 功能 ID：DEV-10 / 全角色 GPT Responses 中转接入
实际分支、HEAD、未提交修改：本机共享工作区；保留原有未提交修改；未提交、未推送、未改写 Git 历史。
本次要改变的用户行为：所有活动模型角色经 Hermes 和本地记账代理使用 gpt-5.6-sol Responses。
本次明确不改变的行为：页面、公开 API/schema、题目版本、TemplateStructureV1、盲解输入白名单和在线模板搜索状态。

## 实际影响

- 直接修改 Hermes Runs provider/model 配置、Responses budget proxy、nonstream/stream usage 记账、健康和 worker 模型状态、独立 solver 路由以及公开配置样例。
- 9 个活动角色仍走既有角色 schema：工作台命令、模板结构解析、旧模板解析、规划、命题、盲解、题目审核、整卷审核及模板搜索角色；在线模板搜索保持不可达。
- 新增工具模块 services/hermes_adapter/run_request.py 与 tools/live_budget_responses.py。代理容器需只读挂载 live_budget_responses.py、live_budget_proxy_http.py、live_budget_receipts.py、live_budget_stream_receipts.py、live_budget_proxy_cli.py、template_parse_mapping_schema.py；既有工具和 schema 依赖沿用原只读挂载。
- 环境契约：HERMES provider key 为 totokens，model.provider 为 custom:totokens；api 为 http://budget-proxy:8650/v1，transport 为 responses；上游固定为 https://drc.totokens.cc/responses。代理密钥变量为 ZHIJUAN_GPT_RELAY_API_KEY；Hermes 仅持有现有 ZHIJUAN_BUDGET_PROXY_TOKEN；活动模型 ID 为 ZHIJUAN_GPT_MODEL_ID=gpt-5.6-sol。所有角色 xhigh、store=false。
- 原试卷、快照、数据库记录、预算账本和历史收据不重写；只读收据仍允许查询此前批准的 DeepSeek parser 回执。账本没有实际请求数/金额上限；保留 limit_enabled=false，不将预留金额说明为供应商实收价格。
- 保持的回归行为：solver 仅获公开题目投影，私密答案字段被拒；parser Run-Ref 与请求角色绑定；请求只走代理；异常或无终态不重试；usage 缺失不冒充真实用量。

## 验证结果

| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| Responses 代理 fake | 验证路由、角色、Schema、usage、reasoning 隐去、SSE与失败对账 | .venv/bin/python -m unittest tests.test_live_budget_responses_contract | PASS，8项 | 同目录 report.md |
| runtime policy | 确认活动可信配置允许 custom:totokens 和单一模型 | .venv/bin/python -m unittest tests.test_runtime_policy | PASS，16项 | 同目录 report.md |
| solver窄网关兼容 | 确认新Runs携带的xhigh选项不会被隔离网关误拒 | .venv/bin/python -m unittest tests.test_solver_public_projection tests.test_blind_isolation | PASS，5项 | 同目录 report.md |
| 实际业务adapter入口fake | 检查HermesHttpAdapter到http_runner的出站请求参数和provider绑定 | .venv/bin/python -m unittest tests.test_gpt_business_run_contract | PASS，1项 | 同目录 report.md |
| Hermes隐藏重试overlay | 确认未知Responses请求结果不会自动重放 | fake overlay test + parent image/container readback | PASS：异常各1物理请求，关闭开关保留原重试，primary recovery拒绝；三容器stream=0/recovery=false/UID可读 | report.md、runtime-patch.json |
| solver重建Role标记 | 确认独立solver出站instructions可通过proxy角色识别 | .venv/bin/python -m unittest tests.test_solver_gateway_proxy_prepare | PASS：gateway出站后proxy.prepare接受 | 同目录 report.md |
| Hermes profile parser | 验证5份profile按已安装 Hermes provider parser 规范化为 codex_responses | .venv Python + vendor/hermes-agent/hermes_cli/config_providers.py fake解析 | PASS | 同目录 report.md |
| 代码行数门禁 | 保证自维护文件不超过200物理行 | .venv/bin/python tools/check_code_lines.py | PASS，0超限 | 同目录 report.md |
| whitespace | 检查补丁格式 | git diff --check | PASS | 同目录 report.md |
| 原生 Hermes /v1/runs及实际HTTP代理 | 检查真实GPT Responses与用量回执 | 父代理单次受控调用 | PASS：completed，严格JSON有效，708+48=756 tokens，ledger id 885 为 SUCCEEDED | runtime.json、integrated-probe.json |
| 部署运行状态 | 确认角色profile、模型列表、/readyz与服务可达 | 父代理部署后读回 | PASS：3角色profile为GPT/Responses/xhigh/store=false，/readyz七组件通过，/v1/models只列GPT，前端HTTP 200 | runtime.json |
| Astra独立范围复核 | 确认provider/Responses协议/隔离/usage/健康证据及必要离线检查 | 独立复核，不执行业务角色完整出卷、页面/窄屏或数据库动作，不再付费调用 | PENDING | 后续新增验收报告 |

## 决策与恢复

批准变更记录：docs/decisions/DEV-030-gpt-responses-relay.md，用户直接授权全角色切换。
恢复步骤：停用新容器，恢复保留的旧容器与先前受信环境/Profile；账本不清理、不替换。
已发现部署问题：bind-mounted start.sh 必须保留可执行位；父代理已修正文件 mode。
尚未确认风险：中转站模型来源与实际账单未独立验证；本次不验收题目正确性、完整业务流程或 UI。
