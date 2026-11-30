# DEV-09 变更影响

用户批准：明确选择AI规划补齐未知字段；工作树有大量既有未提交改动，本轮没有暂存/提交/推送。

调用链：guidance_submission→template_completion→既有workbench消息/outbox→completion_worker/runtime→已知值与总分校验→save_structure→既有GenerationWorkflowService→原规划/生成。

契约：blueprint-design增加template_completion数组；补齐阶段slots为空；普通规划禁止非空补齐数组。planner Skill区分阶段。无新框架、依赖、数据库迁移、前端代码或模型权限。

并发：记录入队时spec_revision，模板和当前任务比较；事务内再比spec_revision；沿用乐观并发和对账，不对未知调用重发。

成本：只有不完整参考模板增加一个固定最多1次调用的规划补齐步骤；不是运行中Agent自行增加预算。完整模板不增加调用。

验证见report.md。现有运行服务未重载，浏览器与真实模型未验证。恢复时只撤销本轮files.json对应差量，不能覆盖其他未提交修改；已有模板/作业无需清理。
