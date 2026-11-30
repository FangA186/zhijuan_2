# 本轮变更影响

任务：DEV-25 / FEAT-DRAFT-FIRST；实际main，HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879，保留用户大量既有未提交变更。
批准：本聊天明确要求彻底重构页面，随后指定极简、动画、图标/SVG与必要文字。

直接影响：出卷首页、头部、六步导航、准备材料、输入框、设置、出题、通用弹层、编辑/检查/定稿容器及说明折叠。新增WorkbenchTopbar、WorkbenchStepNav、WorkbenchMotion和三个主题样式职责文件。依赖新增@gsap/react 2.1.2。
业务门禁依旧调用sixStepAvailable；保留useConversation/useDraftPaper请求语义及版本。学生公开投影、分值整数、教师权限、UNKNOWN不自动重发、修改后检查失效等服务端不变量未改。本次不测试真实模型正确性或新文件打印结果。
受影响验收：MIN-01/MIN-02基本入口和规格、MIN-04状态流程、MIN-N05负向角色控制、FULL-09/FULL-10编辑和下载容器。仅覆盖UI层，不能等同这些整项用例签收。
无数据迁移、无生产发布、无计费调用、无提交推送。

验证：63项前端回归；1440/390六步模拟API回放；真实会话GET与独立浏览器本地输入、角色、刷新、弹层键盘；正常/减少动态效果各2尺寸。详见report.md与运行日志。
可恢复：本轮旧文件已在.runtime/workbench-redesign-before保存，不用git reset或覆盖其他人修改。新依赖锁定在前端package/lock。视觉说明见DESIGN.md。
