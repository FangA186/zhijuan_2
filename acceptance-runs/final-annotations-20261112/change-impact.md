# 影响记录

任务DEV-25；main HEAD 5dca92db，已有未提交文件保留。用户明确将普通对话修改纠正为纸面鼠标标注修改。
直接修改：FinalizeWorkspace/Preview/Document、PaperOperationPanel；新增previewAnnotations、usePreviewAnnotations、PreviewAnnotationLayer、PreviewAnnotationList及样式和前端测试。
调用链：渲染书签→选择节点和区域→暂存批注→现有draft.operate→提案→现有draft.apply(updatePreview)。不改服务端schema/迁移/费用授权/角色边界。
保持：源文件只读、未知绑定不能自动放行、版本失效、学生公开投影、审核员禁用。18项前端回归、构建、桌面/390和边界浏览器验证见report.md。
失败尝试：父组件挂载清空source造成新批注误过期，改为只在会话变化重置；独立审查发现输入滚动与补充要求丢失，分别稳定监听及提升受控输入；测试对旧定稿状态的假设已改为适配实时预览/定稿入口。
恢复：仅移除新增批注props和组件调用，保留此前文字对话及后端提案；用户未提交改动、试卷和评分不回滚。
