# AI 辅助 Word 排版与「AI 调版式」三阶段落地验收报告（2026-11-20）

## 1. 验收范围与批准决策

按 [2026-11-20-ai-word-typesetting-plan.md](../../docs/plans/2026-11-20-ai-word-typesetting-plan.md) 中用户确认的三项决策执行：

1. **阶段 1（根治空白根因 + 8 个受控原子排版工具 + stdio MCP Server）**：
   - 修复 [render_student.py](../../services/draft_first/render_student.py#L62) 中普通题干/小题无条件设置 `keep_with_next = True` 导致的 13 段连续 `keepNext` 粘连与左栏半页留白（改为仅在存在子节点时设置 `keep_with_next`）。
   - 新增 [services/word_layout_agent/](../../services/word_layout_agent/) 模块：`block_map.py`、`renderer.py`、`tools_commit.py`、`tools_table_ops.py`、`tools_para_ops.py`、`tools_ops.py`、`tool_schemas.py`、`mcp_server.py`、`workspace_bridge.py`、`runner.py`。
   - 提供纯 Python JSON-RPC 2.0 stdio MCP Server（`python -m services.word_layout_agent.mcp_server --workspace <dir>`），对外暴露 8 个受控版式工具，含冻结原模板（`FROZEN_TEMPLATE`）写保护、四维 OOXML 完整性门禁、零私有泄露门禁与主机侧独立复核。
2. **阶段 2（DSH 原生 MCP 挂载 + 方案 1B 每次必审制 + 持久化 `layout_override`）**：
   - 新增角色 `word_layout_editor`、输出契约 [word-layout-edit-v1.schema.json](../../contracts/word-layout-edit-v1.schema.json) 与技能 [skills/word-layout-editor/SKILL.md](../../skills/word-layout-editor/SKILL.md)。
   - 在 [tool_policy.py](../../services/agent_runtime/dsh/tool_policy.py)、[launch.py](../../services/agent_runtime/dsh/launch.py)、[process_policy.py](../../services/agent_runtime/dsh/process_policy.py)、[layout_tool_output.py](../../services/agent_runtime/dsh/layout_tool_output.py)、[prompt.py](../../services/agent_runtime/dsh/prompt.py)、[adapter.py](../../services/agent_runtime/dsh/adapter.py) 与 [final_payload.py](../../services/agent_runtime/validation/final_payload.py) 中挂载 `@deepseek-ai/dsh-mcp-client`（使用 Cordis `- insert:` 语法），关闭内置 shell/web/fs/Office 插件，在 macOS `sandbox-exec` 中仅授予 Python 运行时与只读代码目录权限（严格隔离 `.env` 与 `uploads/`）。
   - 新增 [layout_override_store.py](../../services/draft_first/layout_override_store.py) 持久化纯版式调整结果而不递增 `content_revision` 或失效评分/审核，并在 [draft_word_preview.py](../../services/draft_first/draft_word_preview.py) 中优先返回已校验的 `layout_override`（只读 GET 不触发任何模型调用）。
   - 在 [layout_review_canonical.py](../../services/draft_first/layout_review_canonical.py) 与 [layout_review_loop.py](../../services/draft_first/layout_review_loop.py) 落地**方案 1B（每次必审制）**，替代原 canonical Word 预览的只读死胡同；出现 `UNKNOWN` 时进入 `RECONCILING` 且 0 自动重发。
3. **阶段 3（后端交互接口 + 方案 2B 独立「AI 调版式」入口）**：
   - 新增 [workbench_word_layout_route.py](../../services/api/routes/workbench_word_layout_route.py) 并注册到 [main.py](../../services/api/main.py)：`POST /v1/workbench/sessions/{sid}/layout-ai-edit` 与 `POST /v1/workbench/sessions/{sid}/layout-ai-reset`。
   - 新增前端克制交互组件 [DraftLayoutAiPanel.tsx](../../apps/web/src/pages/conversation/DraftLayoutAiPanel.tsx) 与 [wordLayoutActions.ts](../../apps/web/src/pages/conversation/wordLayoutActions.ts)，集成进 [DraftPrintPreview.tsx](../../apps/web/src/pages/conversation/DraftPrintPreview.tsx) 的「打印预览」弹窗。

## 2. 自动化验证结果（最终修改后实测）

| 检查项 | 命令 / 范围 | 结果 |
| --- | --- | --- |
| 200 行单文件门禁 | `.venv/bin/python tools/check_code_lines.py` | **PASS**（`0 maintained files exceed 200 lines`） |
| 项目记忆结构检查 | `.venv/bin/python tools/project_memory.py check` | **PASS**（`features: 29`, `actual_task_records: 53`） |
| 核心单测与回归套件 | `unittest` 覆盖 `test_word_layout_agent_mcp`、`test_word_layout_override_and_loop`、`test_doc_partial_inplace_and_dsh_vision`、`test_dsh_session`、`test_layout_review_loop`、`test_layout_independent_acceptance`、`test_layout_completion_edges`、`test_layout_visual_chain`、`test_batch4_controlled_ai_and_replay`、`test_batch3_generation_and_gateway`、`test_batch2_word_claims_integrity` | **PASS**（**54/54**，含真实子进程 stdio MCP 协议往返 + 真实 DSH 在 macOS `sandbox-exec` 下成功挂载 `mcp-word-layout` 且 0 计费调用） |
| Word 预览 v2 套件 | `unittest discover -s tests -p "test_word_preview_v2*.py"` | **PASS**（**13/13**） |
| 前端类型与生产构建 | `cd apps/web && npm run build` | **PASS**（`tsc -b && vite build`，1.97s，0 报错） |
| 本地服务重载与就绪 | `launchctl kickstart -k` 重载 `api`、`worker`、`web` 后核对 `/readyz` 与 `/openapi.json` | **PASS**（`status: READY`，新路由 `/layout-ai-edit` 与 `/layout-ai-reset` 已上线） |

## 3. 视觉与桌面端浏览器验收（仅 1280×800，只读不触发计费）

- **Word 空白根因修复视觉核对**：对会话 `5b433553-1696-5d64-bd1d-95ce6d16d89d` 的 `render_student.py` 修复后重渲染 PDF/PNG，页数由 4 页收敛为 3 页，`二、基础知识运用` 与 `(1)` 紧接 `一、识字写字` 排在第一栏，半栏空白完全消除。
- **桌面端浏览器实测（角色：教师，环境：`http://localhost:3000/?session=5b433553-1696-5d64-bd1d-95ce6d16d89d`，视口：1280×800）**：
  - 点击「打印预览」后弹窗正常居中打开，可见「Word 预览」（可点击）、「PDF 预览」（不可用禁用态）以及新的「AI 调版式」卡片。
  - 点击「调整版式」展开表单后：输入框「版式调整要求」可编辑；空输入时「执行调整」禁用、「AI 自动巡检」可用；输入 `缩小大题之间的空白` 后「执行调整」即时切换为可用态；未修改状态下不展示「恢复默认」。
  - 控制台错误 `0` 条，4xx/5xx 网络失败 `0` 条，全程 `0` 次 POST / 计费调用。
  - 截图证据：`browser_evidence/cac8e523-1244-46cc-94a0-a6619ecda725/final_step_12.png`。

## 4. 未做项与说明

- 本次自动化与浏览器验收未对线上付费模型触发真实 `POST /layout-ai-edit`（避免未经触发的计费消耗）；DSH 沙箱内真实 MCP 进程拉起与 `tools/list` 同步已在 0 计费条件下实测通过。教师可直接在页面点击「打印预览」→「AI 调版式」→「执行调整」或「AI 自动巡检」进行真实模型调用体验。
