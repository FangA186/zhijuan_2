# 影响记录

DEV-29 / FEAT-ADAPTER、FEAT-DRAFT-FIRST；main HEAD5dca92db，既有未提交修改保留。
直接：dsh office_runtime/tool_policy/launch/adapter/scope，material_understanding/repository，public_errors/jobs及对应测试。
调用方：材料理解及携原件的draft_author使用Office配置；error_explainer/视觉复核仍禁用Office。只读历史结果不改。
无数据schema、模型端点、授权或工具权限扩大；保持强制外层sandbox与原件只读。失败诊断用稳定代码，不包含私有路径，已知本地错误无需额外AI说明。
用户本次明确授权修改和关联检查；真实模型请求未获本轮授权，因此仅做零prompt初始化与本地工具检查。旧失败任务继续保留，不改为成功。
兼容旧展开目录但要求实际技能存在；当前真实验证限Mac 0.2.2-rc.3。策略与回归见report.md。回滚还原本轮接入代码，不修改安装包或历史任务；旧路径缺失环境回滚后仍会失败。
