# 变更影响 · DEV-09
本次依据老师对首页和第一步的修订要求实施。main 工作区已有未提交修改，核对后在现有工作台增量修改。工作台首页通过现有 create 接口建立独立试卷，历史入口及带 session 的 URL 继续读取真实会话。

- ConversationalWorkbench、WorkbenchWelcome、useConversation 处理首页与恢复。首次打开只读列表，点击才创建会话。
- DraftRequirementsStage、DraftRequirementsBrief、DraftRequirementSources 和 WorkbenchFlow 用同一页呈现素材、输入、已发消息与考试设置。文件选择沿用原附件用途、权限及发送规则。
- workbenchEntry.css 与 workbenchTheme.css 负责进场、循环引导和减少动效；不修改后端、数据库、付费调用或文件格式。
- 对照 MIN-05 的受影响范围，验证当前会话刷新和重新进入；对照 MIN-10 的入口权限，验证审核员不能创建。全项目签收及未受影响步骤维持原记录。失败复现、修复、验证见 BUG-20261107-003 和 report.md。
