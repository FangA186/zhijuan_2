# DEV-25 真实整卷浏览器验收与修复影响

授权：用户要求从 shijuan 选真实参考卷，通过实际页面完成全部流程，并明确允许模型调用；随后要求继续修复未完成问题。沿用当前 main 工作区，未提交修改众多，未提交、推送或重置。

本轮直接路径：apps/web/src/pages/conversation/{DraftGuidanceCard,WorkbenchStatusCard,PaperText,PaperNodeView,DraftPaperStage,PaperOperationPanel,CustomerFinalizePanel,useDraftPaper}.tsx/ts；apps/web/src/types/{draftPaper,conversation}.ts；services/draft_first/{document,repository_content,repository_operations,repository_base,operation_scope,text_tables,docx_helpers,render_student,render_teacher}.py；skills/{paper-editor,scoring-planner,answer-author}/SKILL.md；对应定向测试。

行为变化：晚到参考信息只填未编辑字段；初稿隐藏参考总分；支持限定节点多选、整卷范围冻结、完整修改差异及历史回答标识；局部文本必须唯一精确匹配；表格可编辑渲染；答题卡保留作答区；页码、章节编号、教师评分父题编号可辨；评分提案可基于前一提案细化；内容变更后旧提案、评分与产物失效。

接口与安全：没有数据库迁移；整卷空选区在版本检查成功后转换为当前节点ID，不放宽底层目标检查。学生产物不读取教师答案；教师输出仍独立覆盖校验。旧 UNKNOWN/PAUSED 会话保留，本轮为新会话7d194647…，没有重发用户95d6…旧任务。标准排版不承诺复刻原卷。

验证：本轮真实20顶层题/24可作答题，实际DOC上传、教材章节选择、生成、ASK、定向修改、多选修改、整卷修改、评分细化及重绑定；已有初稿Word/PDF实际下载。最终六文件、页面刷新、只读角色与逐页结果以REPORT.md和下载清单为准。

定向离线：60测试+15子测试通过；前端9测试通过；生产构建通过；200行门禁通过。构建仅提示大包体积警告。没有用全量仓库测试结果冒充当前行为验证。

失败保留：局部替换截断在应用前发现；整卷空目标真实任务PAUSED且保留，修复后新任务成功，只改变七个指定节点。旧AI检查保留并按内容、评分版本失效。项目Bug记录005–009已独立登记并同步回读。

恢复：可回退对应代码；冻结的旧提案若执行diff变化会被拒绝，需新提案；旧产物不可冒充新版。不得直接改数据库把失败任务标成功。
