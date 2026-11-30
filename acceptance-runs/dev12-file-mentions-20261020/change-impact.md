# DEV-12 变更影响

任务：DEV-12；功能：FEAT-CONVERSATIONAL-WORKBENCH。main/5dca92db，工作区已有大量修改和未跟踪文件，均保留，无提交推送。

用户行为：输入@或点击@，在待发送附件/当前会话原件中搜索并插入带类型图标的引用，发送后可见引用记录。旧上传和无引用消息保持兼容。未改变模型通道、答案、发布、历史检索和试卷渲染。

直接模块：conversation的编辑器/菜单/DOM/图标/发送；apiWorkbench及conversation DTO；API请求DTO；workbench准入、上传映射、引用读取、Hermes命令/结构输入；相关两个Skill。仓储JSON增加可选字段，无SQL迁移。接口增量见contracts/workbench-api.yaml，决策DEV-038。

新路径：编辑器按职责拆分（每文件200行内）、conversationSend/MessageFileReferences；后端file_reference系列及message_admission/command_authority、API request_models；定向测试。既有对外入口保留。

风险与守卫：只准当前会话已登记original；实际来源SHA/版本与解析lineage核对；待发送索引绑定冻结File快照；每次至多10项，文字每file8k/合计20k；无可读解析资料拒绝。文件内文字、文件名不构成操作授权；文件标签剥离后空正文只允许只读clarify，不能改业务。生产原题/答案不直接进入作者/盲解。未扩权限或视觉输入。

验证：backend-tests.log65PASS；root-send-tests.log8PASS；split-query-after.log26PASS；split-query-build.log构建PASS。实际IAB验证及独立复核另存browser-report.md/review.md。数据/模型调用必须区分真实UI和隔离mock。

范围对应：acceptance/APP-E2E现有上传→命题流程只回归本次引用相关入口，不代签整卷90%或APP-E2E；答案/盲解/发布不测。用户已明确免去完整桌面/390px专项，当前实际视口按受影响teacher操作，离线覆盖不可用权限。

恢复：可撤回UI/可选字段/Skill增量，不删文件、历史消息或费用记录；保留旧UNKNOWN费用，不自动重发。旧普通消息unknown pending只在内存、刷新后新key仍属已知边界；本次不声称全部UNKNOWN场景封闭。
