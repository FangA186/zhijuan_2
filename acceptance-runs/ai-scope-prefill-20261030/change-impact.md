# DEV-22 范围AI预填变更

范围：requirements_hint/scope_hint/guidance/template_completion；新增scope_prefill_contract、JSON合同及生产Skill；agent_runtime角色/提示词/输出校验；ConversationGuidanceCard范围建议和状态展示。

用户行为：仅AI结果提供新范围建议，不再扫描文件行匹配范围；失败/冲突按字段显示，手工编辑优先。模型结构化结果替代事件日志正则读取，结果绑定来源版本，旧程序缓存不再使用。

兼容：原参考卷、正式规格和已完成任务不变；未修改既有requirements_interpreter正式确认合同；独立预填角色没有规划/出卷权限。本次真实调用仅整理当前历史卷范围，未触发生成。

验证：runtime-tests.log、build.log及live/browser证据。留存限制：已有视觉准备支持不足时仍拒绝，未实现任意图文文件全覆盖、持久化队列恢复、完整独立应用签收。决策见docs/decisions/2026-10-30-ai-only-scope-prefill.md。
