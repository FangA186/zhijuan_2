# DEV-25 独立验收检查点（2026-11-14）

结论：FAIL，返修中。HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；大量未提交变更，未提交/推送。

## 本次实际验证

- 原有 test_layout*.py：48 tests OK，退出0；包括未mock分派与递增版本终态CAS测试。日志 layout-tests.log。
- 200行检查：0 maintained files exceed 200 lines，退出0。日志 line-check.log。
- 前端 npm run build --prefix apps/web：退出1，首错 apiDraftPaper.ts:62 TS1127。日志 frontend-build.log。
- 新增独立测试：2项均失败，日志 independent-regressions.log；未mock reviewed_layout/_dispatch/review_layout_pages，以假runtime、假页数、假渲染隔离真实模型。

## 阻断项

1. 新建入口绕过两轮暂停：真实 admit_layout + _assert_idle 在会话当前任务PAUSED时允许新任务；previous_job_id为空便不继承轮次，插入任务repair_rounds缺省0。复现使用SQL边界stub，不是真实Postgres。应拒绝绕过续修确认或按同内容/来源的持久预算限制；只修rebuild不够。关联 BUG-20261114-003。
2. 工具审计跨轮丢失（BUG-20261114-004 OPEN）：先REVIEW真实分派、应用1轮，再PASS，runtime调用两次，CAS成功，但最终review_audit只有最后一轮（期望2，实际1）。layout_review_loop.py 每轮赋值覆盖；显式续修也未复制此前review_audit。需累计并绑定候选/轮次，超限明确处理。
3. 前端仍构建失败；源码核对打印弹窗尚未接入visual_review，类型仍缺PENDING/BLOCKED。前端返修归Gemini。

## 不变量与验收边界

- 单任务自动两轮、UNKNOWN停止、机械FAIL不被AI覆盖：原有离线测试通过；跨任务预算FAIL。
- 候选hash/内容版本：纯函数离线覆盖通过；会话版本、双击幂等和数据库事务尚未真实库验收。
- 工具审计累计：FAIL；dsh实际隔离与工具修改仍未实测。
- 学生公开投影与角色实际API：本次未实测。
- 桌面/390px、刷新、按钮、网络及控制台：浏览器未验证，不能宣称APP-E2E通过。
- 本轮无真实模型、无队列启动、无旧任务重发、无库迁移、无提交推送。
- BUG-20261113-006保持OPEN。旧报告及后端交接中的48项通过不代表新增两项通过。

## 下一步

DeepSeek修复新建入口预算与累计审计；Gemini修构建及暂停/续修UI；回交后ChatGPT独立复验。公共账本保持IN_PROGRESS。Notion本检查点同步总览和已有DEV-25明细；Bug卡同步待后端返修记录闭环，不声称完整同步。

## 记录闭环

finish记录门禁PASS（finish.log），不等于产品验收。current已按账本生成。Notion总览和已有DEV-25明细已更新并回读本报告路径及失败结论；总览367条Bug（333 FIXED、32 OPEN、2 REOPENED）、227份交接、61份结构化报告。001至004 Bug独立明细及同步指纹待返修回交后闭环。查询确认本bot没有相关自动监控。
