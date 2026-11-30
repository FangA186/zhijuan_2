# 流式函数名修复 — Astra 独立验收

**PASS，仅覆盖本次 unexpected_function 根因修复与实际容器加载。** 2026-10-10；Luna 开发与父代理运行重载结束后独立核验。

- 实际运行的 `zhijuan-workflow-20260922-live-budget-proxy-1` 内、`/app` 工作目录，`live_budget_stream_decode` 成功导入。
- 读取容器实际 `live_budget_stream.py` 并做 AST 核对：prepared 确由 `proxy.prepare()` 返回；body 由 prepared 解码；expected_function 取 `body['tools'][0]['function']['name']`，作为第三参数传入 `output_chunks`；`require_function=expected_function != FUNCTION_NAME`。没有只验证孤立 helper。
- 在容器进程内直接调用当前 decoder：两个新函数名 `return_template_structure_v1` 与 `return_workbench_command_v1` 的合成 SSE 均正常输出 JSON 并结束；互换为另一角色函数名均抛 `unexpected_function`；强制工具输出时，裸文本 JSON 均抛 `invalid_output`。
- GET `http://127.0.0.1:3002/v1/readyz`：HTTP 200，READY，generation.ready=true。

证据：`astra-runtime-schema.json`、`astra-ready.json`。已阅读本轮 `report.md`、`runtime-reload.json`；无需再升级 Hermes 或重启服务。

全部合成检查只在进程内运行，Python 使用 `-B`；没有执行真实 `serve_stream`、BudgetProxy.process/forward/reserve、HTTP POST、模型调用、账本/数据库写入，也未读取 Env、密钥、原始日志、试卷或模型输出。未修改产品代码，未重复 build、canary、一般测试或全仓检查。

旧真实任务 `109021e4-2e2d-4f39-8f46-2363306e03ba` 已发送过上游且无终态 usage，费用保持 UNKNOWN；本次没有重放，不能称旧请求免费。真实解析是否成功仍未验，DEV-09 整体验收不在本结论内。
