# DEV-13 变更影响

任务DEV-13 / FEAT-CONVERSATIONAL-WORKBENCH。main HEAD5dca92dbc0623998aae37f8bffeb4d013e104879，大量既有未提交修改保留；无提交、推送或清理。

行为：发送后原位@引用绑定本条真实asset、保持原名，点击复用现有预览和下载；用户右侧、分析/执行左侧、删除可见角色标志。根据真实task阶段和时间区分排队、处理、未知核对，显示页数与实际收到字数；无假百分比。事件断线每5秒只读GET，终态/切会话取消并拒迟到回包。

影响：apps/web/src/pages/conversation/的ConversationMessages、MessageFileReferences、messageInlineFiles、MessageExecution、analysisProgress、ConversationAnalysisProgress、useConversation，types/conversation.ts；services/workbench/structure_feedback、structure_worker、structure_deadline；services/hermes_adapter/budget_receipt；contract task白名单及DEV041决策、定向测试。增加受限事件closeout helper但无API或自动触发。无数据库迁移/框架变化/模型或权限升级。

回归边界：原件仅教师可见，文件URL只来自本会话READY原件，跨会话/同名歧义不猜绑定，React转义；消息发送仍原统一路径。保持answer公开投影/版本隔离与MIN-N06迟到、MIN-N07答案边界，不以本轮测试代签全部minimum-cases。新阶段期限min原总bound与started后单call窗口，不增加次数；semantic期限规则不动；未知不重发，不记零费用。

验证：最终前端18项PASS、后端16项PASS（与deadline45/closeout49专项有重叠不累加）、独立review；前端生产构建PASS，200行门禁PASS。真实教师页面预览/下载/刷新、一次新结构解析自动完成见browser-report。390px用户明确无需重复，未实测；无整卷/答案/发布验收。

恢复：本地代码可按本轮文件审阅回退，保留所有其他改动；不能删除原任务历史/未知费用。服务按原plist恢复，来源不明的服务注销尚不称永久修复。历史d713是否单独校正需受信control-flow证据和独立review，未通过前保持RECONCILING。

最终历史closeout已按独立review执行，见closeout-applied.json及browser-report末节；不代表费用结算或重发授权。终态卡补充已获独立review，生产构建重跑通过。
