# DEV-14 变更影响

任务DEV14 / FEAT-CONVERSATIONAL-WORKBENCH；main HEAD5dca92dbc0623998aae37f8bffeb4d013e104879，保留全部既有dirty路径；无提交推送。

改变：教师确认命题要求前可查看并选择匹配教材封面，多版本明确选择，选定具体ID后原入口提交。确认表单其余值不清空；异步结果不能覆盖新条件。

直接影响：ConversationGuidanceCard及新useTextbookSelection/TextbookCoverDialog/textbookMatches；调用既有api.getCurriculumMaterials、cover GET、submitWorkbenchGuidance。新增/修改定向前端测试，已有UI tests使用已选教材stub验证其原关注行为，另有真实选择gate测试。保持既有服务端material_id/可见性/坐标/名称校验、版本、计费、学生公开投影与MIN-N06迟到边界；未修改合同、数据库、Hermes或权限。无假封面、自动猜第一本或自动开始计费。

验证：report.md、tests.log、backend-compatibility.log、build.log、lines.log、browser-check.json及covers.png。真实教师页按查询/选择/关闭/Escape/修改/单多本/确认前弹窗验证；不以build代验收。用户要求不重复390px，本轮窄屏未测；另角色/整卷生成未测。

恢复：局部可恢复代码编辑，删除本轮入口需人工保留其他修改；无后端持久化写入。首次记录命令误用了系统Python缺yaml，尚未写入任务数据，换项目.venv后登记成功。无不可逆副作用。
