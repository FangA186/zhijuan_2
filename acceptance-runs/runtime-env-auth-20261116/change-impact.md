# 影响

DEV-29 / FEAT-ADAPTER、FEAT-DRAFT-FIRST。main HEAD5dca92db。
直接：services/runtime_env.py、services/api/settings.py、tools/local_runtime_config.py、services/material_understanding/repository.py、services/public_errors/jobs.py及tests/test_runtime_env_loading.py。
影响API/worker/scheduler启动配置及材料认证错误投影；共享加载消除启动方式差异。不改变模型路由、密钥文件、隔离与费用/确认/UNKNOWN规则。历史配置优先级保持工具现有行为。
验证见report.md。用户授权修复既有认证；仅只读模型列表验证，未调用生成。回滚为代码级恢复，私有配置无需改动；回滚旧API loader会再次漏读.env.local，故不能当可用恢复方案。
