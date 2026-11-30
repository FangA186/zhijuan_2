# DEV-25 错误反馈影响

main@5dca92dbc0623998aae37f8bffeb4d013e104879，保留既有修改，未提交/推送。

影响DSH SessionTurnTracker → provider_feedback → StructureFeedback → project_template_task → ConversationTaskFeedback/SubmissionFeedback。新增可选failure与feedback.upstream，不改变原任务终态字段，老客户端仍能读取error与feedback。已知DSH失败码通过工作台安全边界，不把原始异常文字作为页面原因。

不改重试次数/模型调用/计费/审批/学生投影；仅显式回填一条已失败任务的已有诊断元数据，无数据库schema迁移。风险是错误字段误关联/泄漏，已测跨session拒绝、白名单、未知不猜因和非终态不显示完成。回归与浏览器证据见REPORT.md。
