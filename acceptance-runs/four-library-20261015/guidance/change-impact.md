# 变更影响

任务DEV-11；主方案P0/7.1。HEAD 5dca92db；既有dirty工作树，保留他人修改。

直接模块：ConversationGuidanceCard、拆分GuidanceFields/guidanceFacts、workbench guidance/guidance_facts/guidance_submission/guidance_values。调用方保持submitWorkbenchGuidance与guidance POST，新增校验失败HTTP422；不修改schema、迁移、模型、权限或计费。unknown由可编辑空值展示，要求不齐不得派发；明确教师选择优先，源地区不被当成目标地区。

回归范围：教师三学段选择、总分/时长/范围、标题、已确认workflow draft、地区目录、教材身份、题型/分值待补齐提示。证据和结果见report.md、backend-unit.log、frontend.log、build.log、browser-report.json。

恢复：可恢复局部文件修改；无持久化迁移和外部副作用。未完成真实生产生成、学生角色和阶段验收；不以夹具或构建代替实际APP-E2E。既有PG路由setup失败保留backend.log。
