任务DEV-08；main已有大量未提交改动，增量修改。
范围：usePlanner查询生命周期、apiBlueprint只读GET超时、templateParseDisplay阶段/耗时、独立TemplateParseProgress界面，由TemplateDocumentEditor调用；新增定向测试。
调用方：出卷向导和简化配置共用usePlanner；保留原startPlanning/cancelPlanning接口和idempotency key；只读恢复不触发模型。未知任务状态保持阻塞新规划，版本和审核边界不变。
用户批准：2026-10-09明确提出进度展示与持续请求问题。无模型/框架、预算、合同或数据库迁移。
证据：本目录report.md/tests.log/build.log/live-status.json。浏览器真实历史任务请求计数及组件桌面375实测；新模型解析未测。
恢复：仅还原本轮列出的差异，保留先前用户修改。
