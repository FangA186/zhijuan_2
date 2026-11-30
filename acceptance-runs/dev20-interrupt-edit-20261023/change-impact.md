# DEV-20 影响与验证

main共享工作区，现有未提交修改保留；本次不提交、推送或清理Git。

新增control_policy/control_repository/control_reconcile/control_fence/input_revision和工作台控制路由；前端新增WorkbenchControls/controlRequest及类型，并接到原工作台。解析、命令、补齐、Job CAS与complete_slot增加中断保护；上传与既有引用上下文承接修订来源和补充材料文字。改动均在DEV-20任务卡登记。

复用既有JSON状态、commands审计及outbox，不在应用数据库执行迁移。不更换模型、框架、provider、预算或权限；新接口仍local_teacher。保存不调用模型，继续需显式authorize_model；未知只读GET对账。原题和原件不覆盖。

验证：37项后端定向回归、18项前端检查、build及200行通过。隔离真实PostgreSQL/API8020/Web3020、教师1280×900与390×844完成排队取消、运行中待确认/GET终态、编辑/用途切换、保存/刷新、单次重新解析入队、角色禁用、console与布局检查。假网关与无Worker测试环境不等于真实上游/学生卷APP-E2E。

实际API8000已重载，Web3002代码已生效；deployment-verification.json证明用户会话/任务未变化。Worker/Scheduler未重启，避免推进用户队列。回退只需关闭新入口并保留审计与原件；不清除UNKNOWN或旧费用。
