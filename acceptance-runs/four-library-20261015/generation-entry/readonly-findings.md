# DEV-11 实际成卷入口只读核对

2026-10-16。本轮未发起模型、未变更配置、未写数据库、未恢复旧job；只执行本地源码读取和PG只读事务，未读取/保存其他试卷题干答案。原P0 UI不再扩大。

## 现有最窄完整链路

独立新exam的确认spec和冻结blueprint → GenerationJobService.accept_job(exam_id) → PG job/outbox → services.worker.jobs.run_job(仅新QUEUED job_id) → QuestionService.generate_slot_result → question_generation.generate → GenerationContext.run(author/solver/reviewer)。

accept_job包含模板确认/版本、plan_hash幂等、真实readiness/预算和PG原子受理；不能用start_job或直接adapter调用替换此门禁。run_job传递run_event到repo.record_run_event，维修预算事件在额外调用前记录；状态未知由现有失败/对账逻辑处理，不得重发RECONCILING历史run。

作者输入由generation_context.author_input构建，包含整个spec和slot，因此运行前须从受信教师配置与结构约束建立全新spec/slot，确保provided_materials/additional_prompt/template_snapshot中没有原题/答案。question_generation的reference_text_for_originality仅用于受信比较，不应进作者payload。盲解经BlindSolverRuntime.prepare_blind_input，只接候选public_question，再由独立solver endpoint的isolation_gateway白名单拒绝private/answers等字段；作者和solver分别独立运行，不能复用作者上下文/文件/权限。

不推荐现有tools/live_single_question.py直接跑本目标：其run工具固定专属测试数据库、四年级数学单选择种子，还自行启动/收尾API、worker、scheduler。可以借鉴其只读预算/preflight和run_id/usage证据采集，不能伪称已适配三年级语文整卷。

## 当前精确阻塞：提供商偏差

根AGENTS规定生产DeepSeek官方API；当前实际业务adapter.run_stage强制custom:totokens，run_request.build_run_body再次固定tools.live_budget_responses.PROVIDER/configured_model（默认gpt-5.6-sol）；http_runner拒绝其他PROVIDER；solver isolation_gateway固定custom:totokens和reasoning_effort=xhigh。

只布尔核查：DEEPSEEK_API_KEY与ZHIJUAN_DEEPSEEK_MODEL_ID均存在；HERMES_API_BASE_URL/HERMES_SOLVER_API_BASE_URL存在，历史ZHIJUAN_GPT_MODEL_ID配置存在。密钥未读取输出。环境变量存在不能证明当前入口已支持DeepSeek官方；现有链路没有可直接选择官方提供商的已隔离、记账业务入口。不能仅改env、不经适配和隔离回归就开始真实生成。

adapter.execute_author_role/execute_solver_role虽然可直接调用Hermes，但不具备job原子受理/版本/预算闭环，因此不能作为生产成卷捷径。当前主worker/scheduler过期也不应删门禁解决。可先以本地验证内容证明版式，明确不是生产原创或真实盲解通过。

## 既有23题元数据

PG SET TRANSACTION READ ONLY；仅返回身份、冻结规格学段/年级/科目和聚合数量。

| exam_id | job_id | 状态 | 学段/年级/科目 | 顶层result | 叶题 |
| --- | --- | --- | --- | --- | --- |
| bc1153eb-9fb8-5cdd-aad7-cf849c598478 | c7441066-a61b-4c5d-8886-c6a5de2190e7 | COMPLETED | junior/七年级/语文 | 8 | 23 |
| 68a38693-00e3-58f2-aaf9-667bb5cda7be | 5d59c6b8-648b-49f2-9842-5c39700b79fc | PARTIAL_FAILED | junior/七年级/语文 | 4 | 10 |

所以23题不是三年级内容，不得宣称适配当前三年级样卷。未读取其正文、private答案或评分内容。

一次JSONPath聚合语法错误无副作用，改为数据库内recursive CTE汇总children后成功；未将候选节点返回客户端。

## 实现建议及边界

在提供商缺口未明确解决前，仅建议新增tools/reference_layout_generation/preflight.py纯检查（只读输入、检查新job/grade/provider隔离/原文禁入）及entry.py调用既有受理/消费链，不另写adapter或账本。尚未实际新增脚本，等待主代理确定合规提供商及新job受理方式，避免创建无法合法运行的计费入口。
