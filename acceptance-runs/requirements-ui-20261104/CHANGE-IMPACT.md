# DEV-25 影响

前端：WorkbenchFlow整合初稿第一步两个子页；DraftGuidanceCard增加brief变体，guidanceFacts支持尚未就绪数据；ConversationComposer仅增加brief标签。新增DraftRequirementsStage、DraftRequirementsBrief、DraftBriefEditor、DraftRequirementSources及CSS。

原生成请求、材料上传/预览、教材保存、角色校验接口不变。局部编辑只是原form值的替代UI，不新增模型调用。调用者输入仍包含用途策略与确认文字，旧模式继续原表单。没有迁移或改写历史。

风险为未知值伪造、未发送内容丢失、用途被刷新覆盖、隐藏重复表单、只读/新会话缺资料绕过。回归和实际点击覆盖直接行为，未执行计费生成。批准依据为用户“可以”确认图稿，图保存在docs/design/requirements-20261104/approved.png。
