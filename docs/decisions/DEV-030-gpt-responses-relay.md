# DEV-030：知卷模型角色统一使用 GPT Responses 中转

状态：ACCEPTED  
批准依据：用户于 2026-10-11 明确要求将知卷所有模型角色切换到 GPT，并指定中转、模型和 Responses 参数。  
替代关系：替代当前运行配置中以 DeepSeek 为默认生成提供商的部分；不改写 v1.3 产品接口和历史数据。

## 背景

知卷的 Hermes Runs 适配器、独立盲解入口和本地记账代理此前固定使用 DeepSeek/Chat Completions。用户已授权通过现有 Hermes Runs、隔离网关和本地记账代理接入 GPT 中转站，全部活动模型角色使用同一可信模型配置。

## 选择与原因

- Hermes 保持唯一 Agent 框架；Hermes 使用 custom:totokens、Responses 协议访问本地 /v1 记账代理，再由代理请求 https://drc.totokens.cc/responses。
- 全部活动角色使用 gpt-5.6-sol、xhigh 和 store=false。模型、provider、JSON Schema 和响应格式由受信运行配置与代理控制。
- 上游只允许代理持有 ZHIJUAN_GPT_RELAY_API_KEY；代理向中转发送 x-openai-actor-authorization: local-image-extension。Hermes 容器只持有代理内部令牌。
- 继续逐请求记账和历史收据绑定。只在 Responses 报告 completed 且返回真实 usage 时记为成功；失败、截断、缺终态、缺 usage 和传输结果未知保留为未决或 usage 未知，不盲目重发。
- Hermes SDK 的 Responses stream 与 primary transport recovery 自带隐式POST重试，可能在请求结果未知后重复计费。项目镜像只在明确的 ZHIJUAN_DISABLE_MODEL_REPLAY=1 且 api_mode=codex_responses 时将物理stream重试设为0并拒绝primary client recovery。重试保护以独立构建overlay应用，不修改官方vendor checkout。
- 保留现有盲解公开题目白名单、私密字段拒绝和独立 solver gateway。学生/教师业务接口与 TemplateStructureV1 合同不扩展。
- 当前账本没有请求数/金额上限，limit_enabled=false 的运行语义保持不变；不把代理预留金额当成实际账单或报价。
- 在线模板搜索继续由 SEARCH_ENABLED=False 禁用。其旧 Anthropic 搜索容器仍有历史 DeepSeek 专用实现，不接入这次活动 GPT 请求链路。

## 影响和迁移

运行 profile 改为 Hermes providers.totokens.api 指向本地代理 /v1、transport: responses，角色模型固定为 gpt-5.6-sol。预算代理只开放 Responses 路由、强制角色 Schema 与存储关闭，并透传 SSE、记录终态 usage。solver 仍使用独立 Hermes profile、凭据、文件空间和角色权限。

Hermes vendor 来源继续锁定 f925b01791fe052e7d55dc975750c0bd985aff91。infra/hermes-solver/apply_gpt_responses_no_replay.py 在镜像依赖层之后应用补丁；它先核验锁定revision与两份源文件SHA256，再核验唯一锚点，任一不符即构建失败。基础镜像环境开启项目禁重放开关。该补丁只影响这个明确的项目Responses环境；未设置开关或非Responses路径沿用Hermes默认行为。代理重试次数另保持0，Hermes api_max_retries=1代表首次请求一次。

原有试卷快照、模型记录、账本和历史回执保留原值；回执只读验证仍识别此前批准的历史模型。切换需在确认无活动 job 后更新私密环境并按原部署边界重启 author、solver、parser、solver-entry 与代理。恢复时可恢复旧代码/profile/环境并启动保留的旧容器；不清理、不迁移账本。

## 回归与验收边界

本地 fake 检查覆盖 role/Run-Ref 解析、provider/model 强制、JSON Schema、工具拒绝、reasoning 隐去、SSE 分帧与 [DONE]、非 completed 不重试、usage 转换及上游 URL/header。另一组overlay回归对ReadTimeout、ReadError、RemoteProtocolError确认只发一个物理请求；开关关闭时原stream单次重试仍正常；primary recovery在开关打开的Responses路由上拒绝重建，源revision/hash不匹配时补丁失败。solver gateway重建的可信 Role: solver 标记已用fake直达预算代理prepare校验。

真实 Hermes Runs 与页面端到端验收由独立部署检查及 Astra 后续验收完成。本记录不签署真实业务命题、教学质量、账单金额、浏览器页面或生产部署验收。任何供应商模型来源或中转站价格未知时，保持未知，不作推断。

## 2026-10-20 用户指定模型变更

用户明确要求“知卷网页由 gpt-5.6-sol 切换为 gpt-6.1-sol，子代理不用你管”。本次仅变更知卷活动调用配置，不调整开发代理配置。确认无QUEUED/RUNNING任务、无未投递outbox、预算RESERVED为0后，保留账本和历史状态，更新本地环境与budget/author/parser/solver隔离服务及entry的模型环境，再重启既有API/worker/scheduler载入配置。

API health的hermes.model_id与预算/models均为gpt-6.1-sol；新网页语义任务f35c77ff-752f-434f-be3a-5b18ecdf3e75的native run和任务绑定预算回执均记录gpt-6.1-sol。此前gpt-5.6-sol的run记录不改写。reasoning effort、Hermes隔离、严格输出、禁重放、学生卷不生成答案等边界不变。前端旧硬编码GPT-5.6标记改为通用知卷引擎，避免误标历史消息或当前模型。

证据：acceptance-runs/dev11-development-continuation-20261020/model-switch.json、new-model-live-call.json。这些证明配置和请求路由，供应商真实模型内部身份不在本机可独立证明范围。
