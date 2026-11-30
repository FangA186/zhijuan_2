# 队列离线复发诊断与前端假运行修复

结论：本任务始终没有开始执行，不是模型分析耗时37分钟。后台当前仍离线；已修复后台不可用时的准入和页面反馈，BUG-20261021-002保持REOPENED，DEV-13保持IN_PROGRESS。

## 实际任务证据

会话4e5fadc7-66d9-5676-992e-2cff5d4a6f1a，job b49f6dd8-6ba5-4e5c-958a-65982e380a43。17:08:27（Asia/Shanghai）入队，17:51:56由用户终止，数据库状态CANCELLED/v2、会话v3；started_at为空、hermes_run_id为空、run_ids为空、outbox未派发。本任务作用域账本检索未找到预留记录；不是把其他UNKNOWN账或全账单算成零费用。before.json保留标量证据。

当前runtime最后Worker心跳14:55:14，Dispatcher14:55:13。launchd只有API/Web及旧dev08服务，未注册当前local.worker/local.scheduler；旧服务不能代替当前运行链路。停止/注销由谁触发尚无证据，不把旧ImportError或当前附件内容猜作原因。API健康存活不代表后台执行服务已就绪。

## 为什么页面仍显示在跑

原上传和消息路径只保存任务/outbox，没有检查后台服务是否可用。任务因此一直QUEUED；页面按QUEUED和guidance显示解析中、动画和计时，只有长时间排队文案，没有同runtime心跳可用性信息。这与2026-10-21的002同根因复发；旧记录仅恢复过服务，不代表长期守护或准入问题已根治。

## 本轮修复

- 后端快照附加execution_runtime，从当前数据库、runtime和既有TTL的Worker/Dispatcher心跳读取，未知按不可用处理。快照缓存有界，写入准入使用新鲜探测。
- 后台离线时，新上传、命题指令、修订后重新解析、确认继续在新任务/文件落库前拒绝，HTTP503与BACKGROUND_UNAVAILABLE给出明确原因；精确已接收请求的幂等读取仍可用。
- 保存修订、中断、读取原内容仍可使用；不清理队列、不修改UNKNOWN、不启动后台、不重新提交用户任务。
- 页面静态显示“后台服务不可用，任务未开始”；运行中失联显示结果待核对，不擅自改成失败。失败、暂停、取消等终态优先，旧guidance不能维持页头转圈。
- 离线发送及重新解析按钮有明确禁用原因，文字与附件仍可编辑保留；服务恢复后可重新读取状态。SSE标记纳入可用性变化，队列状态没有改变时也能更新后台可用性。

## 验证

- backend-tests-final.log：27项PASS；含新请求无副作用拒绝、幂等重读、探测失败/缓存、终态优先和既有控制、快照、guidance回归。
- frontend-tests-final.log：19项PASS；含无转圈/无运行计时器、失败与取消优先、真实文件渲染仍可显示、发送禁用且保留草稿。
- build.log及code-lines.log：PASS，0维护文件超200行。
- 新增前端失败复现保留before-tests.log；最初guidance门禁遮盖404/409/422的失败保留backend-tests.log，已将门禁移到输入/版本校验之后，未放宽原断言。
- 独立schema、API8020/Web3020，未启动Worker/Scheduler；真实教师页面1280×900/390×844显示离线阻塞，无animate-spin，发送禁用且说明原因；scrollWidth=390，console无warn/error。blocked-desktop.png、blocked-390.png、browser-evidence.json。
- 页面可取消隔离QUEUED任务，刷新后保持CANCELLED，编辑仍可用，后台离线提示保留。
- admission-rejection.json：实际新指令HTTP503；数据库jobs/outbox/messages/files前后计数相同，没有新增任务或原件。
- 实际API8000已重载，Web3002已生效；真实原会话只读复核为“任务已中断”和“后台服务不可用”，0转圈；live-cancelled.png和deployment-verification.json。未重启或恢复用户已取消任务。

## 剩余边界

Worker/Scheduler仍需恢复，注册丢失来源及持久守护策略未解决，因此不关闭002。不自动启动可能唤起旧队列的后台，也不把已取消任务重新排队。当前没有生成新学生卷、没有真实模型调用、没有验证后台在线恢复后的新出卷成功；未使用旧DEV-17成品代替本次证据。

BUG002将更新原Notion卡并fetch回读。本轮不提交、推送、清理Git、清库或迁移业务schema；隔离测试schema与文件证据保留。
