# 变更影响

任务DEV-29；功能FEAT-DRAFT-FIRST、FEAT-ADAPTER；main/5dca92db，保留既有未提交现场。

用户行为：读取材料后的正常模型续轮不再被本地请求次数封顶中止。
直接模块：services/agent_runtime/dsh/provider_proxy.py、launch.py；测试tests/test_dsh_provider_proxy.py。
调用方：材料理解、带文件出题、版式复核、错误解释；无schema/数据迁移/新依赖/模型或Skill改动。
保留鉴权、固定上游、重定向拒绝、请求体限制、deadline、任务取消、权限隔离、用量、未知结果和业务修复策略。调用不再受本地HTTP次数上限，实际多轮调用可能继续计费；本轮只本地合成上游验证，0模型调用。

验证：修前失败before.log；修后tests.log 45+34子测试、callers.log 16、lines.log通过；deployment.json已重载且无活动/待投任务。浏览器/真实模型/完整APP-E2E未测。

批准：用户本轮明确要求修正未经要求添加的本地限制；决策docs/decisions/2026-11-16-remove-dsh-request-cap.md。可恢复代码修改，无迁移；不为回退自动重发旧任务。
