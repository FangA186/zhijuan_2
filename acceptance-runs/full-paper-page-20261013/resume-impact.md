# DEV-09 显式续跑影响说明

关联 BUG-20261014-006；用户明确授权旧965保持UNKNOWN，续跑第二组及剩余题组，保留已完成11题和原蓝图。
分支main，基线HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；保留工作区其他人的未提交修改。

## 实际影响
- 页面重试生成从聊天模型路由改为专用resume API；以exam_id请求，成功重读原session，失败显示错误。
- 原作业续跑仅重置未完成slot并递增resume_attempt；不新建蓝图、不重做READY/REVIEW_REQUIRED槽位。
- API共享job_attempts负责task_ref与run记录key；Worker与run事件校验同步使用新标识，原引用/UNKNOWN保留，新旧回执隔离。
- 题目版本带同一新attempt后缀；已完成题版本不变。
- 工作台task丢失时仅从同exam_id工作流generation_job_id恢复只读投影；不写业务数据。
- 诊断引用读取对应当前attempt；费用汇总仍保留未知，不把旧UNKNOWN清零。
- 无迁移、权限、预算上限、模型、审查规则、渲染内容变更。明确续跑会发生新调用，其费用沿既有账本记录；不自动重放。

## 验证
9项后端定向用例通过，覆盖旧审计保留、已完成槽跳过、新引用、旧回执拒绝、未知总费用保留、task恢复与跨试卷隔离。
3项前端用例通过，覆盖tasknull时使用正确exam_id续跑、仅GET刷新、不发聊天、错误不吞；前端构建通过。
扩展旧activity_stream测试导入失败（不存在的output_chunks），证据保留，未修改外围模块。
实际页面续跑及已完成11题持久状态复核由主代理接续；当前不声称整卷通过。

## 决策与恢复
批准依据为用户本次明确续跑授权及主代理分配。API、Worker、调度器须协调重载；本代理未操作服务或数据库。
恢复时按本次文件差异撤销实现，不能删除已经发生的新旧调用记录；已发生的模型费用不能撤销。

## 根路由实际阻断补充
页面真实请求被exams路由统一current_exam_only拒绝，尚未进入resume service。仅为确切POST resume路径增加本机、存在独立会话、exam_id与绑定generation_job_id均相符的放行条件；不扩大其他接口。完整FastAPI app的TestClient用例修前复现404，修后5项路由+5项原续跑/投影共10项通过；待主代理重启API实测。

## 真实页面续跑验证
主代理重启API后，专用POST续跑成功，会话v22，原generation任务RUNNING且完成11/23保持。第二组resume_attempt=1，旧solver引用保留、新author:resume:1出现；蓝图hash与第一组candidate hash完全相同。桌面及390px运行状态已核对，运行中没有重试按钮，避免重复提交。证据resume-after.json、13-resume-success.jpg、14-resume-390px.jpg。此结果验证续跑链路，不认证整卷生成或学科正确性；后续观察原任务。
