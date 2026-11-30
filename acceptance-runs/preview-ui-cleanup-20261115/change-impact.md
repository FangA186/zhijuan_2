# 变更影响

DEV-25 / FEAT-DRAFT-FIRST、FEAT-REFERENCE-LAYOUT。main HEAD5dca92db，未提交改动保留。
直接范围：DraftWorkspaceTools.tsx、DraftPrintPreview.tsx、PrintLayoutReview.tsx；调用入口为编辑工具栏及打印弹窗。
用户授权：移除普遍化署名入口和无意义技术描述。已保存署名不改、服务接口不删；前端不把未做检查标成通过。必要失败与权限提示保留。
无schema、数据库、模型或打印渲染变化。回滚只恢复三个组件相关行，不覆盖其他用户修改。验证见同目录report.md。
