# DEV-09 后端开发阶段交接

日期：2026-10-10。阶段状态：部分实现，整体未完成；不构成 APP-E2E 或产品验收。未调用模型、未发布、未提交/推送。

## 已实现与证据

- 新增 PostgreSQL additive migration `database/009_workbench_sessions.sql`，保存会话、消息、命令执行记录和文件引用。只在本机专属 `zhijuan_local` 应用；执行前确认活动作业和未投递 outbox 均为 0。
- `services/api/routes/workbench_routes.py` 提供本机教师门禁下的会话列表、当前快照、读取/幂等创建会话、消息幂等写入及 SSE 快照事件。身份复用 `local_teacher`；客户端 `role` 不授予权限。工作台快照明确返回所有业务 capability=false。消息仅持久化并标记 REJECTED，尚未执行任何业务操作。
- `contracts/template-structure-v1.schema.json` 与 `services/workbench/structures.py` 接受严格 allowlist 结构，禁止正文/材料/选项/答案/解析，未知数值为 null，校验层级 ID、`score_x100` 类型和已知总分一致性；空结构拒绝。
- `services/workbench/blank_template.py` 用锁定的 `python-docx==1.2.0` 生成空白 DOCX，再复用隔离 LibreOffice 转 PDF。真实本地烟测 DOCX 36,947 bytes、PDF 43,770 bytes，均为有效格式。
- Web API `/v1/workbench/sessions/current` 返回真实服务快照 HTTP 200；`http://localhost:3000/?view=workbench` 返回 200；API docs HTTP 200。调用 `./tools/start-local.zsh --workbench-only` 已启动/复用本地服务。
- `node tests/frontend_workbench_contract.test.mjs` PASS；结构断言自检 PASS；新增自有文件行数检查 0 个超 200 行。UI 阶段构建证据见 [ui-handoff.md](ui-handoff.md)，本阶段未重复。

## 业务命令覆盖清单

以下方案要求的业务映射均**尚未实现**：教材/学段/年级/册次/地区/用途/时长/总分/范围；题型题数分值/材料分组/作答区/版式；古诗文/阅读/作文/英语词表/附加要求；试卷题面/材料/答案/评分/排序修改；规划与生成；审核意见与通过；历史查找和恢复；现有导出选项。没有调用 Hermes，也没有文本命令回退、mock 或模型口头成功。当前服务端禁止工作台发送、上传、生成、审核和导出。

## 未完成项与限制

- `/uploads`、`/undo`、安全文件下载/预览尚未实现；工作台结构、文件、任务与审核尚未绑定统一版本快照。消息暂不送 Hermes，缺少整套版本化业务命令 allowlist、原子业务保存及撤销/检查失效闭环。
- 本阶段未实现新的轻量专用结构解析 Hermes 工具；现有全文解析链路不能替代该合同。未实现解析一次调用/未知结果对账接线。
- 未接通空白文件存储路由；生成函数未被工作台调用。未完成原有试卷历史投影/恢复。
- 因业务命令与上传功能缺失，`apps/web/src/App.tsx` 保留 UI 阶段的 `?view=workbench` 独立入口，未切换为默认入口。服务确实可打开，但页面功能仍受禁用能力约束。
- 未覆盖远程用户身份；仅本机教师 `local_teacher` 环境。真实模型验收、模板解析、规划、生成、审核、导出均未测且本阶段未触发计费操作。

## Astra 接手入口

- 启动/复用本地专属数据库、API 与前端：仓库根执行 `./tools/start-local.zsh --workbench-only`。API：`http://127.0.0.1:8000`；页面：`http://localhost:3000/?view=workbench`。
- 角色：本机教师，由服务端 `local_teacher` 检查请求来源；UI role 仅展示上下文。
- 当前无付费检查路径：查看页面、`GET /v1/workbench/sessions`、`GET /v1/workbench/sessions/current`、只读结构校验与本地空白 DOCX/PDF 转换烟测。不要执行模型相关路径；capabilities 全部禁用。
- 后端代码修改后，重启 API 前先核对无活动任务和未投递 outbox；本阶段启动没有开始 worker/生成服务。

## 本阶段必要检查

```bash
.venv/bin/python - <<'PY'
from services.workbench.blank_template import blank_docx
from services.template_documents.source_conversion import docx_to_pdf
# 用本交接中自检的最小 answer-free TemplateStructureV1 结构运行。
PY
node tests/frontend_workbench_contract.test.mjs
.venv/bin/python tools/check_code_lines.py services/workbench services/api/routes/workbench_routes.py tests/test_workbench_structure_contract.py
```

结构校验自检与 DOCX→PDF 转换通过；HTTP GET/页面状态通过；上述唯一客户端合同检查通过；全仓套件和真实浏览器未运行，留 Astra 阶段独立核验。
