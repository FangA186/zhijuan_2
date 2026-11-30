# Hermes 更新与 strict Schema 路径修复 — Astra 独立验收

**PASS，限本次版本部署、服务就绪与 Schema 路径根因复验。** 2026-10-10；Luna 开发阶段结束后，由用户指定 GPT-6-Astra high 独立执行。

| 必要检查 | 当前证据 |
| --- | --- |
| 源码与锁定版本一致 | `vendor/hermes-agent` HEAD 等于 `install/hermes-source.lock.json` 的 `f925b01791fe052e7d55dc975750c0bd985aff91`。 |
| 实际容器使用新镜像 | author、solver、template-parser 三容器均 running，实际 image ID 均为 `sha256:e9493e15ab4440a4dd0b985a48b9f06ca12dd48183040d9a1f14ea4af8740817`，镜像 revision label 均等于上述 commit。 |
| 实际 `/app` Schema 加载 | 在运行中的 budget-proxy 容器、工作目录 `/app`，仅导入纯函数 `output_schema` 与 `prepare_strict_request`；两个 role 均加载成功，无 FileNotFoundError。 |
| strict 合同仍保留 | template_structure_parser 返回 `return_template_structure_v1`；workbench_command 返回 `return_workbench_command_v1`。二者 parameters 都是 object，strict=true、additionalProperties=false。 |
| 项目就绪 | 经 3002 代理 GET `/v1/readyz` 为 HTTP 200、READY、generation.ready=true、generation.runtime_verified=true，worker/dispatcher/author/solver/budget 等组件布尔均为 true。 |
| 解析配置 | GET `/v1/health` 为 HTTP 200、OK，hermes.template_parser_gateway_configured=true。该接口另返回 generation.runtime_verified=false；与 readyz 的 true 分别保留，不能用此健康摘要替代实际 readyz 或模型验收。 |

独立代码核对：两个 role 分支现在从已解析 candidate schema 的 `path.parent` 读取对应 schema，复用既有 `/app/contracts` fallback；没有放宽 strict_schema。未发现本次根因复验中的直接阻碍。

证据：`astra-images.json`、`astra-schema.json`、`astra-health.json`。另已阅读开发 `report.md`、`runtime-switch.json`、`project-restart.json`、`schema-reload.json`；历史切换/重启回执不冒充本轮重新执行。

操作边界：Docker inspect 仅捕获后投影输出容器名、镜像 ID、revision 与状态，未输出 Env；容器 Python 使用 `-B`，只读取 schema/构造合成请求，没有调用 BudgetProxy.process/forward/reserve 或真实 HTTP POST。未读取密钥、.env、.runtime、模型日志、原始请求或用户试卷，未重启服务、写数据库、提交任务或触发计费。只写本目录验收证据。

未重复 build、canary、unittest 或全仓测试；未执行真实模型解析、业务重试或 DEV-09 整体验收。该 PASS 证明更新锁定版本已运行、项目 READY、此次 strict_schema_unavailable 的路径根因已在实际容器中消除，不表示所有模型调用都成功。
