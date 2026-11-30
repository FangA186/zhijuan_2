# DEV-08 后端变更影响

行为改变：教师编辑保存后产生新版本受信deterministic检查，GET题目与令牌读取同一快照；native终态回执严格绑定已admit run；持久模式禁止占位审批。

直接调用方：QuestionService list/update/get_validation、PostgresJobRepository、Worker原生事件结算、review GET/POST。前端收到新检查后须展示待复核和501审批原因；浏览器由其他代理验证。

数据兼容：现存候选在007迁移后revision默认1；第一次编辑归档原检查/候选，后续每次归档前版本。保留当前审批历史，不把历史审批暴露为有效当前记录。007本轮未改。

风险与限制：新deterministic检查不能代替真实重新盲解。正式审批与发布仍未接入。trusted reference原创性证据读取失败会409，不空文本放行。任何未知native结果保持UNKNOWN，不自动补算成本或重发模型调用。

回归：79项离线直接回归、6项真实专用PG事务/并发/append-only/HTTP契约测试；未执行计费生成。证据见report.md及对应日志。

批准依据：root转达用户授权核对DEV08并修复方向偏离；root明确批准新检查重建、PG占位审批501与fresh专库003/004/007测试。未进行Git或外部消息/发布操作。
