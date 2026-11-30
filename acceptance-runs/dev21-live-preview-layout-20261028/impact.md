# 变更影响

DEV-21：仅重排工作台的实时 Word 预览与导航状态，桌面宽80vw、高80dvh，窄屏可滚动；任务状态以受信快照原组件显示在可点击浮层，导航展开收起提供动画与减少动态效果支持。原有任务动作、会话版本、模型调用、锁版规则和失败处理未更改。

涉及 WorkbenchFlow.tsx、WorkbenchProgress.tsx、ConversationLivePaper.tsx。已保留用户原有未提交改动。验证及限制见 report.md；当前失败只读诊断，不修改生成代码或发起重试。
