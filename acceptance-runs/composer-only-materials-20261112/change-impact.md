# 变更影响
DEV-25 / FEAT-DRAFT-FIRST，main工作区保留所有已有修改。
范围：DraftRequirementSources、ConversationComposer、PreparationStage、preparationMaterials.css及定向组件测试。
行为：去除单独补充资料/联网搜索；输入框添加和粘贴默认补充，参考卷独立入口保留。
明确参数只用于当前六步准备页，既有其他输入框默认逻辑不改。数据/版本/角色/生成授权边界不改。
回归：附件类型和权限定向16项、1440/390真实浏览器本地暂存与刷新通过，真实提交未测。
恢复：只还原本轮入口删除和明确默认用途参数，不回滚其他工作区变更。
