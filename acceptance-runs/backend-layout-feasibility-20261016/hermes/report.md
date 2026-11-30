# Hermes / native 接口隔离核查

2026-10-16；范围是当前工作树的离线契约核查。未读取原卷正文、历史候选或私有答案，未加载 `.env`，未调用模型、API、数据库或生产任务；未变更生产代码、配置及任务账本。并行工作中的已有修改均保留。本报告不是 APP-E2E、DeepSeek 连通或内容正确性验收。

执行：`.venv/bin/python -m tools.reference_layout_integration.hermes_probe --output acceptance-runs/backend-layout-feasibility-20261016/hermes/offline-contract.json`。12 个断言通过，HTTP 使用 MockTransport，实际网络请求数 0。这里的 PASS 证明缺口存在，不证明生产链路已修复。

## 当前真实链与官方路由

必须保留 `GenerationJobService.accept_job` → outbox / worker → `question_generation.generate` → `GenerationContext.run` → Hermes `/v1/runs`。不能以直接 SDK/模型调用或 `execute_author_role` 代替版本、ready、预算和任务门禁。历史 RECONCILING 不重发。

当前 `adapter.py` 的 `run_stage` 将请求覆盖为 custom:totokens；`run_request.py` 再固定 PROVIDER、configured_model 和 xhigh；`http_runner.py` 拒绝 deepseek；`generation_context.py` 和 worker/planning.py 的请求也写死 provider；`isolation_gateway.py` 既拒绝 deepseek 又重新组装固定路由。仅切 env 或 profile 不够。

固定源码 `vendor/hermes-agent/hermes_cli/providers.py:55` 确实声明 deepseek 的 DEEPSEEK_BASE_URL overlay。因此无需换 Agent 框架，原生 Hermes 路由是可用的设计基础，但本轮只验证源码声明，未执行 runtime provider resolution / 真实服务连接。现有 lock 中固定 Hermes commit 为 f925b01791fe052e7d55dc975750c0bd985aff91；当前镜像还有 Responses 专用 no-replay overlay，需要对 DeepSeek 非流式/流式路径分别复核，不能拿旧镜像证据代签。

历史 `docs/hermes-live-budget-proxy.md` 描述了 DeepSeek ChatCompletions 代理，但当前 `tools/live_budget_proxy.py` 已是 Responses 专用实现；可执行断言显示 `/v1/chat/completions` 返回 404，且不会创建账本。该历史描述不能当作仍可调用的旧实现。原生 DeepSeek profile 直连官方虽然可绕过 Responses 路由，却会跳出现有代理的预留账本；不可作为合规捷径。

## 最小修复边界（尚未实现）

1. 在受信配置建立唯一批准 provider/model 路由及 provider 专属 options，adapter/run_request/http_runner/GenerationContext/planner 消费同一配置；DeepSeek 不沿用 Responses 的 xhigh。不得客户端自选或自动 fallback。health/ready/模型白名单和实际运行配置一致。
2. 在现有预算代理边界新增独立 ChatCompletions transport：固定官方 HTTPS 主机和审定模型；沿用 `reserve` 先预留、`record_result` 后结算；强制输出上限、关闭自动重试，未知结果保留 UNKNOWN。复用账本而非新建空账本或清零；官方最新价格、usage/cached token 和模型支持需要在真正集成时核实。现有 Responses 入口保持兼容。
3. 不能只复用 `bind_receipt` 就认为角色已记账：当前它只绑定 template_parser/template_structure_parser，`budget_receipt.py` 也仅为这两个角色附加回执。author/solver/reviewer 的实际 usage 仍走 Hermes run 事件与 worker 结算。若要将新代理回执绑定所有角色，需显式扩展受信 Run-Ref、角色/模型白名单、唯一reservation绑定及消费校验；不把缺失回执或缺失usage当作零费用成功。保留 run_id/provider request ID 与任务版本绑定。
4. solver gateway 的批准路由/options应由受信配置决定，转发时继续丢弃外来instructions并加载隔离skill，保留独立容器、目录、身份、网络、工具白名单和仅公开输入。不得复制作者会话或挂载作者目录。parser 继续第三端点隔离；辅助调用不得静默走 GPT。Compose/profile/start/readiness与lock证据一并更新。
5. 回归最少覆盖：DeepSeek body/模型不可覆盖、非法options拒绝、作者与盲解隔离、每次上游调用先预留、同task回执唯一性、网络结果未知不重试、输出截断不PASS、取消后迟到、事件落库失败UNKNOWN、run_id/usage版本绑定、job受理与恢复。之后才做独立新job的真实联调；不会恢复旧任务。

## native 成卷的真实 schema 缺口

生产 author 输出是严格 `candidate`：public 题目树 + private.answers/listening_script。public blocks 只有 text/math/asset/table；candidate 额外支持的 diagram 只有 counting_rods，受信 `services/diagram_assets.py` 只会把1–5算筹变成服务端asset。任意作者asset_id被 materialize_candidate 拒绝。ruby、带bold额外字段的text、新mind_map规格均无法通过当前public契约。

native 路径 `services/reference_layout/native_contract.py` 则要求 **slots/assets/teacher_answers**；不存在 public_slots 字段。slots 是具体原卷段落ID到定长字符串片段数组；assets包含4组固定音节数的pinyin、上下各5格mind_map、两句dialogue；teacher_answers是1–20的自由文本。`native_fill.py` 是三年级语文特定样卷填充器，依赖129段落槽/6图和固定body索引，不是通用生成/导出服务。离线断言证明candidate不能直接喂native filler。

当前没有将候选树自动转换为 native slots/assets 的受信桥接，也没有图资产生成的统一公开语义/内容哈希与检查版本。生产 `blind_check` 仅传 public_question；asset block只有asset_id/alt，不传图片字节或native图的完整公开语义。特别是mind_map/漫画/拼音要建立学生可见的公开语义表示，由同一表示确定性渲染并供盲解；alt不能冒充真实视觉理解，目标答案不得进入公开表示。模型不支持视觉时不能宣称图题盲解PASS。

最小衔接应先做受信layout绑定合同：question_revision_id → paragraph slot IDs/片段、公开asset spec/hash → student生成器；private.answers另建teacher投影。检查题目树到槽位的一一覆盖、选项数、分值、长度溢出、共享材料一致性及所有public资产无答案泄漏，再绑定最终渲染内容/hash使编辑后检查失效。若改candidate/public schema，须同步solver gateway BLOCK_KEYS、validators、学生投影、前端/导出和契约回归；仅改提示词不能解决。

## 验收不变量

- Hermes唯一框架、禁止真实请求/旧任务重发：本轮符合；新DeepSeek路由未实现未测。
- score_x100、公开投影与私有答案隔离：现有契约读取核对；native端缺生产映射，不能认定已符合整卷生产要求。
- PASS/FAIL/REVIEW、版本与预算可信：本轮未伪造业务检查或进度；新provider与新资产版本绑定待实现。
- 实际浏览器/桌面窄屏/教师审批/真实模型题目正确性：未测。未更改可见页面。

这是隔离研究产物，无新生产行为，没有登记旧任务完成或改写current摘要；后续集成由主任务统一决策并补影响记录/批准依据。
