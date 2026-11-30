# DEV-25 新建入口修复影响记录

- 分支 main，基线 HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；大量既有未提交内容保留，未提交/推送。
- 用户行为：新建默认先初稿，不需要在第二步发现并手动切换新流程；未知旧题型有明确暂停原因，修复不无限循环。
- 直接模块：workbench/new_session、repository、workbench_routes、WorkbenchFlow；exam/template_structure；workbench/template_binding；requirements/validation、worker。
- 对外兼容：HTTP 新建默认切换；现有会话不变，重复幂等键不升级。内部 legacy 创建路径保留。无数据库结构迁移。
- 安全/模型：未知题型保持拒绝，修复最多三次；UNKNOWN 不重发。测试经过真实页面授权触发模型；未改密钥/运行框架/权限。
- 直接回归：37 项通过；隔离 PostgreSQL 8 项通过；前端构建通过（已有 chunk 大小提示）；200 行门禁通过。
- 实际页面会话：1c790b30-3ada-5f30-89aa-832de4976bea，Chrome，localhost:3000/API8000，教师。
- 页面路径：新建→原DOC附件→搜索新教材五年级语文上册→勾选第一至第四单元→保存25目录项→发送要求→确认江西上饶/90分钟/正式考试→点击生成初稿。
- 全流程结果在 REPORT.md 单独记录，未完成步骤不算通过。用户原会话293cd7f0的CANCELLED旧任务不重发。
