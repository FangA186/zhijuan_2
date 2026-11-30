# DEV-16 心跳、页面状态与热更新修复

2026-10-21，本机main HEAD5dca92dbc0623998aae37f8bffeb4d013e104879，保留既有dirty；用户授权修复并以后同步Notion。本轮不重发原模型run，不生成答案/新题、不锁版或降低保真门禁，无git提交推送。

## 已修并生效

1. 本机worker普通启动与launchd入口统一threads/concurrency1。AMQP消费循环独立于长任务；晚ACK、prefetch1、原任务状态幂等与UNKNOWN规则保留。isolated heartbeat4s/sleep14s真实Rabbit对照：solo断线/starts2/redelivery1，threads只执行1次且22次采样consumer始终1。34离线及独立34通过。部署前active0/pendingoutbox0/budget RESERVED0/queue ready0 unacked0；实际worker PID49721 threads1，consumer1，旧RECONCILING快照与19条UNKNOWN receipt完全保留。详情worker-report、heartbeat-probe、deploy-before/after和review。
2. 生成卡blocked优先，明确规划已完成但尚无试卷；paused/cancelled/partial failure/ready也静态。rendering且题目COMPLETED不冒称整卷文件完成。无假百分比、动画或重规划按钮。缺版式时显示本地分析入口，guidance在尚无锁版条件时禁止重新确认生成，避免同要求重复规划；已确认教材展示为只读。缺失execution.version不再显示vundefined。
3. 教材custom hook增加官方React Refresh reset标记，Babel实测forceReset，开发实现变更不复用旧hook槽位；当前浏览器无新增React异常。历史控制台错误不删除。开发重挂载可能让未提交草稿回到服务器已保存值，本轮不声称草稿持久化。

## 当前真实会话和未解决项

用户aee87dba会话原规划cc9353de/run8b30在22:31完成；本轮通过实际页面点击“分析参考卷版式”，新增纯本地job783622e0在14:52:29Z开始、14:52:31Z完成，保留原plan，未调用模型。会话v12得到6页/319元素版式候选和6页PDF预览，preview asset009e9b4a。

当前question_bindings=0，存在MULTIPLE_SECTIONS、FONT_SIZE_UNCERTAIN、DOCX_PAGINATION_UNVERIFIED、DOCX_NON_TEXT_ELEMENTS、DOCX_BLOCK_UNLOCATED。状态仍REVIEW_REQUIRED/blocked，复杂化学图文定位和绑定能力尚未完成，另记BUG010 OPEN，不能当>=90%排版或成卷通过。

## 浏览器证据

IAB教师1280×720，当前会话冷载和HMR检查，当前blocked静态可见、重规划按钮0、继续生成禁用且原因明确；没有Hook error，原卷/已确认要求保持。真实点击本地prepare→排队→自动终态。下载版式预览当前session-bound endpoint返回200 application/pdf/475870bytes、%PDF签名；实际downloadMedia保存到Downloads/009e9b4a-26e1-4024-ab0b-a71d68d4d57c.pdf。首版误用原件asset endpoint404，导致下载工具超时，失败HTTP证据保留preview-http.json；已改用既有会话绑定+SHA校验的preview路由，preview-http-final及真实下载通过，新增路由断言。

截图browser-final.png，DOM/console browser-check.json（errors=[]），layout-after.json。未实测386秒真实付费规划，只做隔离加速心跳及真实本地版式任务；非教师角色/完整新卷/390px（用户已明确不重复）未测。没有声明APP-E2E/产品最终签收。

## 回归与记录

最终前端21项、版式guidance后端11项、worker离线34项（独立review重复不累加）通过；最终构建/200行通过。相关保真/锁版规则未放宽。ADR DEV042记录运行机制、迁移、回退与独立评审边界。

BUG20261021-007心跳、008状态、009热更新为FIXED；010复杂化学绑定为OPEN。四条Notion创建后逐条fetch回读标题/状态/根因并登记内容hash，notion-readback.json。后续沿现有AGENTS Bug流程持续记录，未解决不得标已修。
