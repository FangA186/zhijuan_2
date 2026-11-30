# 变更影响
任务DEV-25；功能FEAT-DRAFT-FIRST。Git现场main，存在大量用户未提交/未跟踪修改；仅修改当前入口与新增定稿UI模块，未提交。
批准：用户要求参考已生成的设计图修改前端。
直接路径：WorkbenchFlow.tsx、useDraftPaper.ts、Finalize*.tsx、finalizeState.ts、finalizeAction.ts、finalizeWorkspace.css；新增frontend_finalize_workflow.test.mjs。
调用方：原四步工作台第4步；原CustomerFinalizePanel保留供评分/检查和兼容入口。无服务端API/schema、数据库迁移、模型配置或权限规则变更。
组合采用+确认依然两次独立受控请求，显式同一用户确认；第一次失败不发第二次；捕获第二次目标版本，丢响应重试不换键。中间失败不宣称整体完成。
验证：report.md、tests.log、confirm-network.json、browser-states.json和downloads.json。
恢复：仅撤回本次新增组件和WorkbenchFlow/useDraftPaper对应差异，不重置其他修改；保留用户业务数据。
未测：新模型调用与全学段产品验收。付费按钮状态通过拦截请求验证，实际下载与组合确认则使用真实API。
