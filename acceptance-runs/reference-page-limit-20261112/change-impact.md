# 变更影响
任务 DEV-11 / FEAT-REFERENCE-LAYOUT；范围为参考卷页数准入。
直接文件：services/workbench/reference_page_vision.py、services/agent_runtime/dsh/prompt.py、services/hermes_adapter/vision_input.py；回归：tests/test_reference_page_capacity.py。
调用方：TemplateStructureRuntime 及其私有页图发送；不改变 schema、数据、模型或工具权限。
用户授权：2026-11-12 明确要求去掉12页限制。保留所有页面，仍按总字节和像素控制容量；单次读取页数增加可能增加请求用量，不自动分批或重试。
验证及未测范围见 report.md；40项回归及真实原件离线组装通过。
回退：只恢复本次三处数量检查，不回滚共享工作区的其他改动。历史任务和冻结数据保持原样。
