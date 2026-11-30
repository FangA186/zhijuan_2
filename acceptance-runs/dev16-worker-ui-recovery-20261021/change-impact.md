# DEV16 影响记录

任务DEV16：长任务队列心跳、页面blocked状态、开发HMR及当前缺版式入口。main/5dca92d，既有dirty不回滚，无提交推送。

启动命令从solo1改threads1，两个入口统一共享helper，生成wrapper仅代理受测入口；保留AMQP心跳和晚ACK/prefetch/幂等/未知对账。线程不是强杀隔离，崩溃重投仍依赖原状态/CAS保护。采用隔离队列真实慢任务对照及独立review，再在active/pending/reserved全0时重启实际worker；未知job/账本hash不变。

UI：workflow状态优先，题目完成和排版完成分开；blocked不得显示假spinner/15%或重复模型重规划。无版式显示本地prepare；预览仍待核对，session-bound URL及SHA权限校验不变。复杂Word0绑定不能锁，OPEN。guidance缺版式时禁确认，其他blocked原因不重分类。HMR强制hook调用方重挂载，不保证未提交表单持久化。

修改及依赖见DEV16 target_files/独立handoff。元数据/服务端门禁/任务预算/Skill/模型与学生公开投影无扩展，无迁移。生成wrapper不纳入开发记录敏感路径快照，仅受测helper与部署安全计数入证据；初次记录尝试.runtime路径被记忆工具拒绝后改记录受维护入口，不关闭排除规则。

验证worker34、最终前端21、layout-guidance11、build/200行及教师真实页面/本地任务。来源保真、MIN-N06迟到幂等、UNKNOWN不重发与锁版检查保持；整卷90%、非教师和390px未验。回退需停止空闲worker再切换命令，不能在任务中途替换或清unknown。
