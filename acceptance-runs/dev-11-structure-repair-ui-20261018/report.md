# DEV-11 受限结构绑定修复入口

## 行为与范围
为当前失败且模型已完成结果增加网页恢复动作。snapshot 的 structure_repair 白名单复用后端 repair_eligibility(job)，再验证当前会话、任务ID及最新上传原件模板ID；不根据前端失败字符串猜测资格。

页面在服务端允许修复时显示“修复结构绑定”，按钮旁明确说明将调用模型、单独新增受限修复任务、不生成答案、不重跑原解析任务、每个原任务限一次。只有当前 FAILED、parent_job_id 一致、eligible 且未 attempted 时可以点击；busy、UNKNOWN/RECONCILING、运行中、旧parent与重复提交均禁止。客户端首次发送即记住parent并禁用，不因网络未知自动重发；刷新可只读核对服务端状态。

API POST `/v1/workbench/sessions/{id}/structure-repair` 无body，携带 If-Match 会话版本与 Idempotency-Key。复用 useConversation mutation及snapshot读取，409/412按原有策略刷新；事件流继续追踪新任务。

## 文件与影响
- services/workbench/snapshot.py：安全资格投影及当前来源绑定。
- apps/web/src/types/conversation.ts、lib/apiWorkbench.ts：新增可选字段与API。
- pages/conversation/StructureRepairAction.tsx、useConversation.ts、pages/ConversationalWorkbench.tsx：按钮、发送及单次状态。
- tests/frontend_structure_repair.test.mjs、tests/test_structure_repair_projection.py：资格/禁用、费用告知、请求合同、跨会话/过期来源回归。
- 无数据库迁移，无答案/生成流程变更；后端POST另做只读上游完成态与精确错误校验才准入。当前接口候选资格不替代POST校验。

## 验证
- `node --test tests/frontend_structure_repair.test.mjs`：3 项 PASS。
- `ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_structure_repair_projection tests.test_attachment_structure_status tests.test_workbench_snapshot_projection tests.test_native_layout_projection -v`：13 项 PASS。
- `npm run build --prefix apps/web`：PASS。
- `.venv/bin/python tools/check_code_lines.py`：PASS。
- 浏览器未验证；主线程负责实际恢复点击。未操作当前任务、重启服务或调用模型。

## 交接
后端 eligibility helper 与POST由 live_parser_fix 负责；本次仅负责上述页面和snapshot。服务端单次准入与精确错误校验以其验收报告为准。仓库存在大量此前未提交变更，未提交代码。回退时只移除本次字段、调用和按钮，不覆盖既有附件状态及原生投影。
