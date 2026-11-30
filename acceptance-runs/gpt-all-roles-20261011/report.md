# 全角色 GPT Responses 接入：开发与离线检查

日期：2026-10-11  
任务：DEV-10。用户明确授权活动角色从 DeepSeek 切换到 GPT 中转。开发仅使用 fake fixture；未读取密钥文件、未连接数据库、未请求远程模型或触发计费调用。

## 已实现

- Hermes 请求将 provider/model 固定为 custom:totokens / gpt-5.6-sol，reasoning_effort 为 xhigh。provider profile 使用 Hermes 原生配置格式，Responses transport 指向本地 /v1 代理。
- 代理只接收 Responses 请求，依 instructions 解析可信角色及 parser Run-Ref，按角色重建 JSON Schema 请求，拒绝任何非空工具集，强制 store=false 和 xhigh。
- 上游请求固定发到 https://drc.totokens.cc/responses，并附带用户指定的 actor header。Responses SSE 保留事件帧边界，屏蔽 reasoning 事件与reasoning输出项，依真实终态usage记账。
- HTTP 200 但状态非 completed、响应不完整、usage 缺失或流终态不明时，不报告成功、不盲重试。未知/截断状态保留账本。
- solver 的公开题目白名单、答案字段拒绝和独立 Hermes 路由保留。历史试卷和旧 DeepSeek parser 回执不重写。
- 健康模型列表、适配器健康状态、Worker 心跳及本地 runtime profile 指向 GPT。在线模板搜索依旧被固定 gate 禁用；其历史 Anthropic 搜索容器仍有独立 DeepSeek 专用实现，但不属于本次活动调用路径。

## 离线验证

- .venv/bin/python -m unittest tests.test_live_budget_responses_contract tests.test_runtime_policy：24 tests passed（8个代理fake，16个runtime policy）。覆盖角色和 Run-Ref、可信模型、Schema 替换、工具拒绝、reasoning 筛除、token usage 转换、上游路由/header、SSE完整帧与 [DONE]、非 completed 状态未知且只调用一次。
- .venv/bin/python -m unittest tests.test_solver_public_projection tests.test_blind_isolation：5 tests passed；覆盖 build_run_body 生成的 xhigh model_options 到 solver narrow gateway 的实际 validator 路径，以及公开题投影/答案字段拒绝。
- .venv/bin/python -m unittest tests.test_gpt_business_run_contract：1 test passed；覆盖 HermesHttpAdapter -> http_runner -> build_run_body 的离线 admission 参数，确认provider/model/xhigh可信值并覆盖provider绑定。
- .venv/bin/python -m unittest tests.test_hermes_model_replay_overlay tests.test_solver_gateway_proxy_prepare：3 tests passed。临时overlay源副本验证锁commit/hash/文件权限，ReadTimeout/ReadError/RemoteProtocolError每种异常只发1次物理请求，关闭开关时常规stream重试保留，Responses primary recovery被拒；solver重建的Role标记直达proxy.prepare并通过。
- 使用已安装 vendor Hermes 的 config_providers 解析5个活动 profile：provider totokens 规范化为 Responses/Codex transport，api、key_env、extra_body、xhigh均符合预期。
- .venv/bin/python tools/check_code_lines.py：0 个文件超出200行。
- git diff --check：通过。

## 后续门槛

父代理在确认无活动 job 后更新私密环境并重启 author、solver、parser、solver-entry 和 proxy。随后执行了一次固定 workbench_command 的原生 Hermes Runs 探针：admission HTTP 202，run_id 为 run_5095673b071b45e4a72697162958769b，completed=true、partial=false，严格 JSON 有效；中转响应报告 708 input + 48 output = 756 tokens。预算账本新增 id 885、status=SUCCEEDED、model=gpt-5.6-sol；部署前的884条记录保留。未发送试卷数据、未执行业务动作或数据库迁移，价格未核验。证据在同目录 runtime.json 与 integrated-probe.json。

部署读回显示三个 author/solver/template_parser 容器均使用 custom:totokens、gpt-5.6-sol、Responses、xhigh、store=false；solver gateway 实际 model=gpt-5.6-sol，API readiness 的7个组件全部通过，/v1/models只列 GPT，前端 HTTP 返回200。solver build_run_body 到窄 gateway 的 xhigh 选项兼容修复另由离线假数据回归覆盖。

Hermes no-replay overlay已由父代理应用并部署。base镜像为 sha256:e9493e15ab4440a4dd0b985a48b9f06ca12dd48183040d9a1f14ea4af8740817，补丁 sha256 为 11f11e0d70a44a440a4d533eedbfad64c58c39eab3577d5684dcc604f3171e7b，新镜像 sha256:a89cdbbe45cd4dbb525b21ec82f1e9583a3014e509bd4f8100a51affcdab3636。三个角色容器均读回 retry flag=1、stream_retries=0、primary_recovery=false；源码可由uid 10001读取。构建/运行记录见 runtime-patch.json；未产生额外模型调用。

Astra复核范围仅限provider/Responses协议/solver输入隔离/真实usage回执/no-replay镜像哈希与健康证据及必要离线检查；不执行完整角色出卷、业务正确性、UI浏览器/窄屏或额外付费/数据库业务操作。父代理确认job/outbox为0后已重启solver-entry、业务API、worker与scheduler，start-generation返回ok=true、ready。no-replay overlay部署完成，Astra限定只读复核已PASS，两项P1均CLOSED，见同目录astra-review.md。中转站来源与账单金额仍未验证。

## 最终记录闭环

Astra限定迁移复核PASS后，主代理使用项目原生handoff命令补齐了最终公共源码的files现场快照，并如实标出全局监测到的历史contracts差异未纳入本次验收。`project_memory.py finish --task DEV-10` 最终返回PASS、issues为空，见record-gate.json。该门禁只证明记录闭环；DEV-10/整体FEAT-ADAPTER仍未标成完整产品验收DONE。此前Astra报告所述门禁FAIL是补齐快照之前的状态，不影响其模型迁移PASS结论。
