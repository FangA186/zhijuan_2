# Astra 独立复核：全活动角色 GPT Responses 切换

日期：2026-10-11（Asia/Shanghai）  
任务：DEV-10；仅验收本次模型路由迁移。  
最终结论：**PASS，仅限本次全活动角色 GPT Responses 迁移**。初次复核发现的两项直接阻断已修复，并经最终源码、针对性 fake 证据与实际运行容器公开源码读回复核关闭。下文保留初次失败证据，避免把修复前结果改写成通过。

## 范围与证据层级

- 独立读取最终业务 adapter、Runs 请求、solver gateway、Responses proxy、SSE、账本/历史回执源码、直接调用方、profile 与 Compose。
- 读取同目录 report.md、change-impact.md、runtime.json、integrated-probe.json、DEV-10 交接及 DEV-030 批准决策。用户批准 GPT 替换，因此不以旧 DeepSeek 基线阻断迁移。
- 本复核独立 GET：2026-10-10T17:42:26Z，API /healthz 与 /readyz 为 HTTP 200，readyz 七组件全部 ok；3002 根页面 HTTP 200。healthz 返回 custom:totokens / gpt-5.6-sol。根页面可达不等于浏览器业务验收。
- 三角色独立 state 卷、实际 profile、proxy 模型列表、旧账保留及一次真实探针采用父代理 runtime/probe 证据，本复核未读取凭据、私密环境、原始模型日志或数据库。
- 父代理探针：run_5095673b071b45e4a72697162958769b，completed=true、partial=false、JSON有效；708 input + 48 output = 756 tokens；新增账本 id 885 SUCCEEDED。没有据此签署其他角色完整业务、题目正确性或供应商价格。
- 不重复开发已通过的 30 项直接离线检查。发现具体风险后只执行两个零网络/零数据库的 fake 复现；公开健康 GET 另列。

## 初次阻断与失败证据（最终均已关闭）

### GPT-REVIEW-01 / P1：Responses 断流后仍会隐式重发

`vendor/hermes-agent/agent/codex_runtime.py:1152` 硬编码 max_stream_retries=1；1344 行的物理请求循环在 1381–1392 行遇到 ReadTimeout、ReadError、RemoteProtocolError 等时重发。该路径既不读取 api_max_retries，也不读取 auto_recovery_cycles。请求已经发出或已经收到 token 后的断流不能证明供应商未计费。

外层 `vendor/hermes-agent/agent/turn_api_error.py:363` 还调用 primary transport recovery，返回 True 后重置 retry_count；`agent_runtime_helpers.py:1187` 的恢复函数没有项目 provider 或 profile 禁重试判断。纯 AST 提取该函数并使用 fake agent/transport、替换 sleep 的复现确认：custom:totokens、codex_responses、retry_count=max_retries=1、auto_recovery=0 时，ReadTimeout 仍返回 True。

经父代理补充授权，本复核只读正在运行 author 容器的上述公开源码，确认硬编码 stream retry=1 存在，primary recovery 没有 profile/totokens guard。因此问题不是未部署的本地文件差异。代理的新请求会产生新 reservation，普通 author/workbench 请求没有 parser Run-Ref 去重保护。

最小修复：在固定 Hermes 构建入口对本项目受信 profile 禁止 Responses 物理重放和 primary transport recovery；保留 SDK max_retries=0、单次上层尝试、无 fallback/auto-recovery。需纯 fake 异常检查证明代理只收到一次 POST，并确认重建的三个角色运行容器加载补丁。

### GPT-REVIEW-02 / P1：solver 出站重建丢失可信角色标记

`services/hermes_adapter/isolation_gateway.py:128` 验证入站后重新构造 instructions，但没有保留或重建 `Role: solver.`。当前 blind-solver Skill 与 SOLVER_OUTPUT_INSTRUCTIONS 也不含该标记。

`tools/live_budget_responses.py:38` 要求唯一角色标记，`tools/live_budget_proxy.py:44` 拒绝没有角色的新请求。独立纯 fake 按当前 gateway 表达式组装出站内容，调用 proxy.prepare，结果为 role=None、HTTP 400 unsupported_request。现有 solver 测试只覆盖入站 validator，未证明重建出站到 proxy 可用。

最小修复：在 gateway 受信 instructions 中显式加入唯一 `Role: solver.`，保持公开题白名单和答案字段拒绝不变；增加完全 fake 的重建出站→proxy 准入检查并重启 solver-entry。

## 最终修复复核

### GPT-REVIEW-01：CLOSED / PASS

- `infra/hermes-solver/apply_gpt_responses_no_replay.py` 只对固定 commit `f925b01791fe052e7d55dc975750c0bd985aff91` 和两份固定源文件 SHA 应用唯一 anchor 替换；全部预检在写入前完成，替换保留源文件权限。官方 vendor checkout 经独立 git status 检查仍为 clean。
- 当 `ZHIJUAN_DISABLE_MODEL_REPLAY=1` 且 api_mode 为 codex_responses 时，新增物理重试策略返回 0，primary transport recovery 直接返回 False。原 SDK max_retries=0、上层单次尝试和关闭自动恢复的配置保持不变。
- 独立阅读开发新增的 `tests/test_hermes_model_replay_overlay.py`：实际 mock Responses.create 抛出 ReadTimeout/ReadError/RemoteProtocolError 时各仅一次物理请求；覆盖 primary recovery guard、正常未启用开关的原有重试、revision/hash 不匹配拒绝、mode 保留。开发报告两项 overlay 测试与一项 solver 出站测试共 3 项通过；本复核未重复运行该测试集。
- 最终独立 docker exec 只读 author、solver、template_parser 三容器公开源码及唯一非秘密开关；以 UID 10001 提取并执行两个纯策略函数，均为 retry_switch=1、stream_retries=0、primary_recovery=false。三个实际镜像均为 `sha256:a89cdbbe45cd4dbb525b21ec82f1e9583a3014e509bd4f8100a51affcdab3636`。
- 三容器的 codex_runtime.py SHA 均为 `d8014bfd075e403f6f3ce8651430c0e3ddb9f6f9cb755d40959b68135dceab65`，agent_runtime_helpers.py SHA 均为 `e95aab980d22e578a83ae501d4700df4f03969d3d151ef1be922e7bf224041c1`，与 runtime-patch.json 一致。
- 独立计算补丁文件 SHA 为 `11f11e0d70a44a440a4d533eedbfad64c58c39eab3577d5684dcc604f3171e7b`；Dockerfile 显式应用 overlay 并设置禁重发开关，solver Compose 的 build.args.HERMES_REVISION 与锁定 commit 一致。install/hermes-source.lock.json 分开登记官方 commit 与 runtime_patches，未把项目 overlay 声称为官方源码。

### GPT-REVIEW-02：CLOSED / PASS

- 最终 `isolation_gateway.py:128` 从受信代码显式重建唯一 `Role: solver.`；公开题投影、递归答案字段拒绝和 xhigh model_options 保持原有约束。
- 独立阅读 `tests/test_solver_gateway_proxy_prepare.py`：调用实际 Handler._forward，mock 的上游捕获重建后的 instructions 并交给实际 proxy.prepare；fake Skill 故意没有 Role 标记，准入仍为 200 且 declared_role=solver。这覆盖了初次测试遗漏的出站边界。
- 独立 docker exec 读取 solver-entry 的公开 gateway 文件，SHA 与最终本地文件一致：`bc4e70ab2159fe4912903218b3a48ad944649928877c0af06d97ea795f1a77c1`；容器启动时间为 `2026-10-11T04:56:34.646572794Z`。父代理部署记录确认该次重启在角色修复后完成。

最终部署健康采用 runtime-patch.json 的七组件全部通过证据。补丁部署后没有新增真实模型请求；原先 756 tokens 的真实探针只证明正常 Hermes→Responses→记账链路，补丁错误路径由针对性 fake 和加载读回证明。新镜像没有重新执行付费探针。

## 已符合的迁移要求

- 新请求经过 Hermes→本地记账代理→固定 https://drc.totokens.cc/responses，无额外 /v1；非空工具被拒绝，服务端强制 schema、store=false、xhigh。actor header 与用户要求一致。
- 八个活动逻辑角色的 adapter/调用方使用可信 GPT 路由；solver 与两个 parser 角色选择专用 transport。配置与 runtime 证据为 gpt-5.6-sol。
- Responses SSE 保持帧分隔，屏蔽 reasoning 事件/输出项；只对 completed 与有效真实 usage 记录完整成功，缺 usage 标为 SUCCEEDED_USAGE_UNKNOWN；非 completed/缺终态不会被代理记为完整成功。
- 旧 DeepSeek 模型只在历史回执只读检查中允许；新请求模型由 configured_model 验证，不重写旧试卷/旧账。
- solver 公开题白名单、递归私密字段拒绝与重建输入仍在；三角色独立 state/profile 采用父代理部署证据。
- 在线搜索 SEARCH_ENABLED=False，旧 Anthropic/DeepSeek 搜索实现未进入本次活动链路。
- 账本为仅记账模式、limit_enabled=false；未把预留金额声称为真实账单或已启用预算上限。

## 明确未签收

不执行付费模型请求、历史试卷重跑、完整出卷、业务写入/迁移、UI/窄屏或学科正确性验收。真实探针与旧账保留采用父代理证据；中转模型来源及实际价格未独立验证。

DEV-10 finish 记录门禁仍为 FAIL/IN_PROGRESS。父代理最新实输出的直接失败项是最新 handoff 未覆盖任务匹配到的路径，包含共享工作区历史 contracts 差异；FEAT-ADAPTER 的 NOT_RUN 是元数据，不是独立门禁失败原因。本次范围 PASS 不代表该记录门禁通过，也不代替整体功能或阶段签收。
