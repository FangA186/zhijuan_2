# 本次变更影响

任务：DEV-11；功能：FEAT-REFERENCE-LAYOUT。批准依据：用户2026-10-15明确要求一键工具不让用户填坐标，并处理反复出现的DOCX定位提示。

原工作区存在大量未提交/未跟踪实现；受影响文件原先均未跟踪，修改前副本保存在 before/，未覆盖其他模块或Git状态。

- 前端：ReferenceLayoutCard 变为简洁状态与已有结果操作；ConversationMessages、ConversationalWorkbench 去除坐标/锁定回调；messageSteps 不再输出内部码和哈希。
- 后端：extract_reference_layout 合并同一PDF行的Word来源关联，保留 blocks 原始信息和模糊定位状态。
- 测试：新增前端组件状态渲染回归、后端同位置重复绘制和模糊匹配回归。
- 接口/schema、权限、来源hash、锁定准入、成卷隔离、预算和模型调用不变，无新增依赖或迁移。
- 回归：历史会话无技术控件、原件预览可访问、桌面/窄屏及教师/审核员/管理员显示；锁定版本不可误用；模糊坐标不得默认通过。
- 自动保真成卷仍未闭环，界面修复不能提升其完成状态；测试结果详见 report.md。

恢复：按 before/ 逐文件核对后恢复本轮差异；无不可逆数据操作，不使用Git reset。
