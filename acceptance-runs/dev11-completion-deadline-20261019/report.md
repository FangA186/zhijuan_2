# DEV-11 本地入队过期分类修复

范围：仅模板补齐任务的模型调用前期限检查及既有待对账任务恢复。OFFLINE_PASS + 目标作业服务路径恢复；不是学生卷完成验收。

实际作业 d8e65654-c772-44c4-bc43-2e0c02d0db3f 的期限为 2026-10-19T14:50:20.327171+00:00，worker 开始时间 2026-10-19T14:53:08.135811+00:00；无 hermes_run_id，usage 为 {}。旧代码将 adapter 在 POST 前返回的 DEADLINE_EXPIRED_BEFORE_ADMISSION/TIMED_OUT 一并记为 RECONCILING，缺 run ID 后无法恢复。

新代码只有带时区的开始时间不早于期限，且无 run ID、无 usage 时，证明本地不可能准入；普通 run 和只读 reconcile 均终止为 FAILED。worker 同时识别 adapter 明确的调用前过期错误。started_at 早于期限、时间字段缺失/不合法、存在用量或 run ID 的情况，不据此推断失败。已有 run 保持 GET 对账，真实未知不重发。

验证：15 项定向离线测试 PASS；check_code_lines.py 为 0 maintained files exceed 200 lines。回归涵盖本地证明、不足证明、既有 run 的 GET、明确过期 TIMED_OUT、普通超时与 UNKNOWN、补齐约束与既有未知分类。命令见 tests.log。

主代理通过普通 reconcile_workbench_message(job_id) 路径将目标作业结束为 FAILED；本代理随后实际只读 PostgresJobRepository 得到 FAILED，以上时间/run/usage证据一致。主代理报告三个旧 UNKNOWN 未变；本报告不将其算作独立复核。没有手动修改数据库或重发该调用。本地无准入证明不等于费用账本零费用认证；usage {} 不作为零用量。

不变量：未更换 Hermes；未放宽结构、分值和公开投影；真实未知继续对账；不增加预算或自动重发。此修复无 UI 代码变化，页面完整交互与最终成卷验收由主任务单独记录。未声称 APP-E2E 或题目质量 PASS。
