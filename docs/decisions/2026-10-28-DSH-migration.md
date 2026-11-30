# 决策：Hermes → DeepSeek Harness (dsh) 后端迁移

日期：2026-10-28。状态：**已切换为默认引擎**（2026-10-29，`ZHIJUAN_AGENT_ENGINE` 默认 `deepseek_harness`；Hermes 仅作显式回滚）。真实运行已覆盖 solver、author、DOCX/PDF 文件读取与取消；author/parser/planner 全量与整卷成卷仍待继续验收。

## 1. 授权与依据

用户明确要求将当前后端 Agent 框架 Hermes 完全替换为 DeepSeek Harness（dsh），并授权本会话先出计划、由执行 agent 落地。执行计划见 `docs/plans/2026-10-28-deepseek-harness-migration.md`。

本决策改变的旧规则：`docs/02_技术选型与架构.md` 与 `docs/06_DeepSeek_Hermes接入指南.md` 中「Hermes 是唯一 Agent 框架」。批准条件是「真正的 dsh 执行全部生产 Agent 任务」，不是 Hermes 类改名、也不是手写 API 循环冒充 dsh。其余边界（React/FastAPI/PostgreSQL/Celery/RabbitMQ 不变、销售卷保真、私有答案隔离、费用/幂等/审核、不接题库检索、首版不接 RAG）继续生效。

## 2. 决定

- 后端 Agent 框架由 Hermes HTTP Runs 切换为 **DeepSeek Harness**，通过官方 `dsh --profile sdk` 的 **stdio 上行 newline-delimited JSON-RPC** 驱动（与官方 Python SDK `deepseek-harness-sdk` 完全同构）。
- 采用「每任务独立 `dsh` 子进程 + 独立 `DSH_HOME` + 独立工作区 `cwd`」模型，把 Hermes 的常驻 HTTP 网关改为按任务隔离的子进程；实现 `reference_code/adapter_contract.py` 中立化后的 `AgentExecutor` 协议。
- 官方 Python SDK 轮子（`deepseek-harness-sdk` / `deepseek-harness-runtime-bin`）在本机公开 PyPI 无法解析（`pip index` 无该包），因此后端直接以内嵌 `dsh` CLI 为子进程驱动，避免依赖不可安装的轮子；若后续官方发布锁定轮子再切换，二选一并记录理由。
- 模型端点仍走当前批准的 DeepSeek 官方路由；实际模型名、上游域名由执行时配置核验，不凭本计划假定（本机 dsh 默认 `provider=deepseek-official`、`model=deepseek-flash`）。

## 3. 版本锁定

- 本地已验证的 dsh 运行时：`dsh --version` = **0.2.1-rc.3**（Electron 桌面宿主，`/Applications/DeepSeek Harness.app/.../runtime/cli/bin/dsh`）。
- SDK 线上协议握手身份：**`deepseek-harness-sdk-runtime` v0.0.1**（无版本协商，无兼容承诺，属 pre-release 语态）。
- 来源：官方 `https://github.com/deepseek-ai/deepseek-harness`（实施以锁定版本源码+运行结果为准，不默认追 master）。

## 4. 能力矩阵（P0 出口，已实测）

| 能力 | 结果 | 证据 |
| --- | --- | --- |
| sdk profile 启动，stdio JSON-RPC | 通过 | 子进程 `dsh --profile sdk` 拉起成功，stderr 无污染 |
| `initialize` 握手 | 通过 | 返回 `{serverInfo:{name:"deepseek-harness-sdk-runtime",version:"0.0.1"}}` |
| `shutdown` 干净退出 | 通过 | rc=0，独立 `DSH_HOME/profiles/sdk` 建立 |
| 方法集（源核验） | 通过 | `initialize`、`session/prompt`、`session/resume`、`session/wait`、`session/working-directory/get|set`、`shutdown` |
| 通知集（源核验） | 通过 | `session.event`、`session.status`、`subagent.started`、`subagent.finished` |
| 会话持久化 | 源码确认 | `session-persistence-jsonl`（`$DSH_HOME/sessions`）；`session/resume` 恢复，不送新输入 |
| 终态/最终回复 | 源码确认 | `turn/end` → `data.reason.kind`；`assistant/message` → 最终文本；`session/wait` 空闲后返回 |
| 取消 | **无逐 prompt 取消** | SDK 无 cancel/close 方法；放弃一轮 = 终止子进程（SIGTERM→SIGKILL）；未知状态不得假称已停止 |
| 用量/记账 | **待真实运行确认** | `dsh-token-meter` 存在；usage 在 session 事件中的确切字段须一次已授权计费运行核对 |
| 文件/Office 读取 | **待真实运行确认** | `skill-office`+`office-to-pdf`+`tool-fs` 插件存在；页/图覆盖须真实原件核对 |
| 模型整轮端到端 | **未运行** | `session/prompt→assistant/message→turn/end` 需已授权计费调用；本会话无计费授权 |

## 5. 集成要点（与现有后端的对应）

- 请求构造沿用角色 Skill 与 scoped 输出协议（`skills/*/SKILL.md` + `tools/scoped_output_schema.py`），只把 Hermes 的 `provider=custom:totokens` 中转改为 dsh 直接路由；输出校验、公开投影、盲解隔离、预算收据逻辑保持不动并迁至中立模块。
- 预算代理：dsh 子进程环境变量 `DEEPSEEK_BASE_URL` 指向现有可信账本代理，保持 `tools/live_budget_*` 记账连续性；实际格式由 `tools/deepseek_json_contract.py` 实测后适配。
- 取消/恢复：dsh 无原生 stop，改为「PID 层终止 + 迟到结果只读对账」，不复制 Hermes 的 `/v1/runs/{id}/stop` 假设；重复消息/崩溃窗口沿用 UNKNOWN/RECONCILING 守卫。
- 盲解隔离：solver 使用独立 `DSH_HOME`+`cwd`、禁止挂载答案/作者/历史材料，不靠提示词隔离；`validate_public_question` 等护栏迁入中立工具继续生效。

## 6. 迁移策略（向后兼容过渡）

- 新增中立模块 `services/agent_runtime/`（`AgentRequest`/`AgentResult`/`AgentExecutor`）与 `services/agent_runtime/dsh/`（JSON-RPC 客户端 + 适配器 + 工厂）。
- `reference_code/adapter_contract.py` 保留为中立契约的向后兼容别名（`RunRequest=AgentRequest`、`RunResult=AgentResult`），存量调用点无需一次性整体改写；逐批迁移到引擎无关工厂。
- 公共校验/投影工具（`schema_validator`、`final_payload`、`budget_receipt`、`skills_loader` 等）从 `services/hermes_adapter/` 迁至中立位置；本决策落地后再移，避免正常调用继续导入 `hermes_adapter`。

## 7. 影响与后续

影响：所有生产角色（第 5 节全量清单）、健康检查、启动依赖、事件映射、取消/恢复、账本代理、浏览器状态显示与契约命名。历史报告/旧库引用/只读审计中出现 Hermes 不算未替换；正常业务代码与启动仍依赖它则未完成。

后续步骤（P1→P4）：中立合同字段（`engine`/`engine_version`/`session_id`）、持久运行记录、隔离与文件能力、全角色迁移、真实验证与切换。完成条件是执行计划第 9 节，非改名、安装包或单次连通。