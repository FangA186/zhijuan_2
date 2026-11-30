# 影响
DEV-25 / FEAT-DRAFT-FIRST，用户明确要求缩小卡片、真实封面与多教材牌堆。
修改DraftRequirementSources，新增SelectedTextbookCard、TextbookStack及textbookStack.css。使用既有封面只读接口，不改变服务端模型/选择合同，不新增依赖。
入口由“整卡更换”调整为独立右上角更换；牌堆点击只翻看，单本封面可查看范围。原有模板/材料用途和权限不变。
回归：MIN-01/02入口和范围的UI部分、MIN-N05只读限制；15项前端及6组浏览器通过，真实生成/完整阶段验收未覆盖。
来源/行为批准：当前用户请求；恢复可单独移除新组件并恢复前次文字卡，不改教材会话数据。
