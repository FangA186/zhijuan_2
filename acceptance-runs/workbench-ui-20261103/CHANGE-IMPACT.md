# DEV-25 UI布局变更影响

main，保留既有未提交修改。用户批准docs/design/workbench-20261103/approved.png后实施。

修改：ConversationalWorkbench、WorkbenchFlow、DraftPaperStage、PaperNodeView、PaperOperationPanel、CustomerFinalizePanel。
新增：DraftStepNavigation、DraftQuestionOutline、DraftWorkspaceTools、DraftScoringStage、draftWorkspace.css。
直接调用方：既有useDraftPaper与原操作/评分/检查/确认/版式/导出API，无后端修改或数据库迁移。

四个显示步骤映射已有内部页面0/1（教材与要求）、2（编辑）、新增4（评分检查）、3（定稿）。新增4只负责前端页面组合。导航只读，不意味着授权AI或签收。原历史版本、附件、题目和评分不修改。

风险检查：目录跨材料组顺序、范围选中、隐藏页面评分动作与编辑动作混淆、只读输入、未准备打印预览、过期评分说明、窄屏横向溢出。真实页面与35项检查覆盖上述直接行为，见REPORT.md。未测计费生成和最终文件，本次不新增这些调用。

恢复可回到旧前端布局；由于没有数据迁移，无需回写或删除业务记录。不得回滚其他未提交修改。
