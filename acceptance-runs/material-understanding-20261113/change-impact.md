# DEV-29变更影响

批准：2026-11-13本会话计划与开始指令。HEAD 5dca92db，main，大量既有未提交变更保留。

直接范围：services/material_understanding、services/public_errors、Agent角色/私有运行环境、队列分发、上传/补充附件/快照、draft_first设置与原件输入、前端材料页/设置页/公共错误接收。
新增固定材料理解schema、错误对象schema和对应生产Skill；来源版本和已保存人工字段保留。无数据库迁移，复用会话JSON、job和outbox；历史记录不批量重解析。Linux隔离尚未落地，明确拒绝无隔离执行。

API新增POST /v1/workbench/sessions/{sid}/preparation/understanding；snapshot新增material_understanding。新上传在draft_first模式只保存；原legacy任务与解析器入口保留。公共错误保留HTTP失败语义，AI不能改变错误码、重试权限或执行动作。

成本：统一理解最多一个直接阶段和一个文件补救阶段；模型服务错误/未知不自动重发。错误解释一事件一次、600输出token与8秒期限，轮询复用事件结果。新模型通道只转发既有官方Messages协议，不更换供应商。

验证与未测范围见report.md。实现与本机验收不等于上线签收。恢复须先等待新任务终态，再按本轮文件差异撤回接线；不得整体reset用户工作区或清除历史运行。
