# DEV-25 工作台改版影响
基于 main（5dca92db），工作区已有大量未提交修改。本次按 11 月 7 日交接计划变更 draft_first_v1 的教师界面，保留旧会话入口。

| 用户行为 | 实现及依赖 | 验证 |
| --- | --- | --- |
| 两张素材卡、补充资料条、核对要求与返回 | ConversationalWorkbench、WorkbenchFlow、DraftRequirementSources、DraftRequirementsStage、DraftRequirementsBrief、DraftGuidanceCard。复用教材、库筛选、网页、文件预览与对话组件。 | materials.log、browser.json |
| 暂存及恢复 | useComposerResume、useUploadPurposes、useFileMentions、mentionResume。当前标签页以会话标识保存草稿，待发送文件使用浏览器历史条目，已提交状态重新读取 API。 | materials.log、390-pending.png |
| 修改与评分 | DraftPaperStage 双栏目录与试卷，点改面板、评分项回题、版本与历史；复用 PaperOperationPanel 与原提案、评分接口。 | edit-network.json、edit.log |
| 核对预览、确认、文件列表 | FinalizeWorkspace、FinalizeSteps、FinalizePreview、FinalizeDownloads、finalizeState。预览与文件子视图分离，继续使用现有 adopt、confirmation、artifacts 接口。 | confirm-network.json、browser.json、version-before.log、version-after.log |
| 弹窗及视觉 | WorkbenchDialog、workbenchTheme、教材目录、试卷库、公开资料、操作记录、简报编辑及应用内原件预览。打印文档保持原排版；手机适宽去掉重复补偿。 | mobile-fit-before.png、mobile-fit-after.png、浏览器截图 |

未修改服务端接口、数据库结构、角色授权服务、模型调用或任务幂等协议。浏览器验收创建了专用会话及提案夹具，未生成模型任务。撤回本轮改动时应按上述模块逐项比对，保留同文件中用户原有修改。MIN-05、08、10、11、N05 的受影响行为见 report.md；全项目签收保持原状态。
