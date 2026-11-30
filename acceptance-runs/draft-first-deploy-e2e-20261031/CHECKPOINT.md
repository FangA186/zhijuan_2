# 活动目标检查点（未完成）

目标：本地新模式部署和完整网页流程验收。用户明确要求完成，目标保持active。

已在本地zhijuan_local应用010（7表），原有12个PAUSED/RECONCILING任务未重发，API由原守护拉起，业务worker与scheduler恢复。独立会话aad4b1a3-b01d-5a8d-ab85-95c045852007，IAB tab1，参考文件本目录reference.docx（合成5题无分值）。新教材历史七上前两课＋七下隋朝第一课，通过网页选择、上传和输入说明。

真实参考解析98ae1653-20a1-4e4d-b677-6be9b1e2edd6完成；真实初稿161b5f9d-90e3-4dc7-9fbc-06bd98e8e04c完成，内容v1、5题、2个root；修复前端只渲染第一个root及启用按钮不可达。

ASK 6e64ef70-45d5-4164-909a-b29acd3f3348因有效source引用被拒暂停；修复允许当前节点/来源ID后新ASK923e4427-6cde-42f4-aec8-9bd16198992a完成，内容未改。

MODIFY0991e425-b9c8-4bd7-95c5-899e5f869063提案经UI应用，内容v2，只改q1，其余节点完全相同（single-question-edit.json）。

SCORING1a15ad93-4e6e-4b12-9d8e-e1ca6d4a4ccf三次后成功，评分v1已由UI应用：q1/2/3各10，q4 30，q5四子题各10，q5小计40不重计，maximum10000 unknown空。补评分owner当前节点说明；评分按钮之前忽略输入，现使用实际输入；明细预览已加。

初稿4文件READY，下载校验哈希/字节一致；浏览器实际下载/Users/fangzengxing/Downloads/student_docx.docx，匹配artifact；Word可读、学生3页PDF/答题卡2页PDF逐页已看。还未定稿。初稿PNG中答题区跨页但无漏题裁切。

当前质量检查job bbeed035-af11-4989-a38d-bcd038b33889 最近仍RUNNING，首轮因issues.node_ids引用未知节点进入修复。必须查询此job状态，不因等待时间重启。刚补paper-reviewer prompt仅允许document节点（目录ID不合法）和worker的allowed_review_node_ids＋可执行修复错误，worker尚未重启以保护当前调用。

下一步：完成质量建议→客户确认→六种最终文件（学生Word/PDF、答题卡Word/PDF、教师答案Word/PDF）并真实浏览器下载与视觉→编辑/撤销验证确认与文件失效→恢复可用最终版本→角色/窄屏/刷新/错误/幂等→记录Bug/Notion/hand-off/finish→completion audit后才update_goal complete。

当前代码改动待汇总：WorkbenchFlow模式入口/active stage、DraftPaperStage全部root+任务错误、DraftTaskStatus新组件、workbenchStatus新模式分支、ConversationalWorkbench隐藏未定分数、PaperNodeView中文标签/选项号；useDraftPaper只读与进行中禁用；PaperOperationPanel评分使用输入和明细；ScoringProposalSummary新组件；DraftArtifactPanel下载URL解析/初稿定稿过滤；CustomerFinalizePanel按当前revision过滤建议并显示错误；repository_content/scoring应用后清confirmation_id（API已重载）；worker允许ASK来源引用及评分/审核ID提示；paper-editor/scoring-planner/paper-reviewer prompts；render_student选项独立字母和定稿总分；docx_helpers用途中文化。测试frontend_draft_roots/test_draft_option_labels/test_draft_ask_citations新增，旧draft_panels文案断言和draft_review_fixes有效schema夹具更新。

build通过；后端46测试、最近前端7测试通过（更广前端14先前通过，新改动需终检）。运行进程worker最新1629、scheduler97325；API pid使用lsof实际取，不用陈旧pid文件。dev08 worker61112/API78287不触碰。

无提交/推送，不动用户95d6旧PAUSED。完整目标未完成，不能把当前文件下载等局部证据当成全部功能验收。
