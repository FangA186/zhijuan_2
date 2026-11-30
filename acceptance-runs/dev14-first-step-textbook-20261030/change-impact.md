# 影响与恢复

范围：WorkbenchFlow/WorkbenchProgress、ConversationGuidanceCard、useTextbookSelection及新useFirstStepTextbook。只改变主工作台选择位置和两阶段共享状态；旧调用方未传受控教材时保持原行为。正式提交继续经过既有材料身份与范围确认校验。

新增本地草稿键zhijuan:textbook-draft:<session_id>，内容仅material_id和based_on确认身份。恢复失败明确提示，不能以序列化本地对象代替服务器教材。没有数据库迁移、后端API变更或模型调用。代码回退不影响原服务器规格；本地草稿不自动确认任何要求。

用户授权依据与行为定义见docs/decisions/2026-10-30-first-step-textbook-selection.md；测试与浏览器证据见同目录report.md。
