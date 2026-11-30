# 变更影响

任务DEV-22，BUG-20261030-004；main/既有未提交变更保留。
范围：需求理解状态投影、阶段文案、loading/错误/断连反馈；不改命题或修复算法、审批、文件、预算及历史任务。
新增progress.py、requirementsActivityState.ts、RequirementsProgressIndicator.tsx及2测试；调用方为需求结果卡/第一二阶段工作台/状态导航，RequirementsInterpretation追加可选progress字段，旧快照兼容。
无需DDL，API只读字段增加；无模型权限、费用和安全边界变化。API重新加载，Worker和原模型任务不重启。
回归：report.md及日志。回退前后端显示改动不改变存储任务；不能用超时文案推断失败或自动重发。
批准依据：用户要求旋转loading、真实运行反馈及错误显示。未做本次总分冲突修复/新整卷验收。
