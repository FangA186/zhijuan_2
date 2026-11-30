> 最终变更说明：用户随后明确要求停止测试并注释后端待核对项拒绝。已注释确认和生成读取中的review_items阻塞判断，删除新加的guidance前置拒绝，并撤销前端禁用。下述36/6项、构建和浏览器PASS属于此前方案，不能证明最终修改通过。最终修改未测试、未执行生成。

# DEV-09 本次变更影响

功能 FEAT-CONVERSATIONAL-WORKBENCH；分支 main，HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879。工作树存在大量既有修改，本轮只修改两个Bug列出的文件；未暂存、提交或覆盖其他修改。

## 实际影响
- 确认要求卡片展示真实结构阻塞原因并禁止继续；错误保留服务端原因。
- guidance推导、确认入口和模板投影共用blocking规则；缺分不均分、推断字段仍需确认，恢复AGENTS既有分值与可信确认不变量。
- 调用方：snapshot、TemplateService.rehydrate_workbench_structure、save_structure_version、工作流确认、ConversationMessages、useConversation。
- API结构不变、无新依赖、无迁移、无模型/Skill/权限变更；分值以score_x100整数保留。仅重启已确认本仓库8000 API，未重启worker/scheduler或重发旧RECONCILING任务。
- 新文件仅测试与本轮证据/记录。没有参考卷正文、答案或密钥写入报告。

## 验证
- 修前5项定向失败：before-tests.log。
- 定向后端36项、前端6项、前端构建通过；backend-tests.log/frontend-tests.log/build.log。
- Chrome教师桌面及窄屏，表单、禁用按钮、复选框、刷新、控制台和GET-only网络通过：browser-report.json。
- 当前会话v15提前拒绝两次422，五张持久化表指纹不变：live-before.json/live-after.json。

## 决策与恢复
用户报错授权局部修复；恢复既有安全边界，无新放宽规则。源码前快照保存于*.before.txt；恢复时只撤销本次差量，勿覆盖共享工作树后续修改。
当前原卷仍有未确认题型及分值；未授权计费生成，未做整卷APP-E2E或阶段签收。
