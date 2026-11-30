# DEV-08 用户范围变更：上传必填与补充命题要求

本轮为用户明确授权的FEATURE范围变更：暂时关闭查找参考卷，用户上传完整参考卷成为确认、规划和生成的必要条件，增加可选教师补充命题要求。未伪造新Bug ID，未调用模型、提交或推送。常用DB和实际服务部署由root负责；本代理仅写授权fresh测试库。

## 行为与合同

- ExamSpec新增可选`additional_prompt`字符串，原输入最多4000字符，服务端trim后作为canonical字段保存。非字符串或超长拒绝；不是搜索prompt、Skill instructions或工具授权。
- 既有canonical spec变化机制会增加spec revision并取消旧plan确认。冻结spec继续进入planner/author/reviewer，三种生产payload额外明确`teacher_requirements`。盲解仍仅接收public_question，不接收补充要求或私有答案。
- POST `/v1/exams/template-search/jobs`返回410，detail.code=`REFERENCE_SEARCH_DISABLED`，在service factory/数据库操作之前拒绝。畸形body仍由既有HTTP schema拒绝。
- 服务start、Hermes search runtime、search/read函数、工具reserve/dispatch都关闭准入。没有新增生产环境变量或绕过开关；固定policy是当前产品范围，旧历史实现保留供以后审查。
- Worker不会claim或启动检索runtime。尚未发外部调用的旧QUEUED任务取消；已含run ID或STARTED/UNKNOWN工具证据的异常排队任务进入RECONCILING，原usage和unknown保持，不重发、不清零。
- 历史GET、原文件阅读和取消/对账路径保留；这不代表旧search候选仍能作为当前命题来源。
- 确认、generation模板解析、原文原创性读及冻结context要求受信模板source_kind=`upload`。客户端source_kind不作为事实：旧search来源即使在请求里冒写upload，也被受信repo拒绝。
- 原有完整性、manual completeness acknowledgement、blocking review、current confirmation pointer、版本、地区、教材及purpose约束继续执行。缺upload的规划准入422 detail.code=`REFERENCE_UPLOAD_REQUIRED`；生成准入AcceptError422同code；确认HTTP同structured422。
- get_current_selection额外从受信模板版本读取source_kind，帮助前端恢复已有upload来源。客户端canonical确认引用仍不接收这个标记。历史缺provenance的冻结plan需要按当前upload要求重新确认/规划；不改旧历史结果。

## 直接调用入口

规划输入：services/blueprint/planner.py `planning_input(spec,skeleton)`。
作者输入：services/exam/generation_context.py `author_input(spec,slot,local_id)`。
复核输入：services/exam/question_review.py `review_candidate`调用ctx.run的reviewer payload。
缺upload：services/exam/template_generation.py `generation_template`；PlanningService.start在admit/readiness前执行；GenerationJobService.accept_job在find_by_plan/readiness/admit前执行；confirm_blueprint亦复用。
生成Worker：question_generation.generate先检查frozen_template_context与受信原件来源再创建角色调用；单题regenerate既有stub仍拒绝，不存在同步旁路。

## 本轮验证

- `direct-tests.txt`：66项直接离线PASS，无skip。含新生产policy边界、规范保存/最大长度、spec/plan失效、prompt冻结、upload要求、旧search对账与安全负例、冷导入及stream回归。
- `search-tests.txt`：49项search相关离线PASS，无skip。其中与66项重复，不合并虚构总数。
- 保留历史search的job_service/worker/Hermes runtime和deadline用例显式采用test-only policy mock，验证尚未删除的隔离、未知对账、用量与停止规则；它们不是当前搜索功能准入PASS。当前policy的新安全用例没有mock政策：证明HTTP factory、service admit、Hermes container start、provider search、URL fetch、reserve/claim均未执行。
- `postgres-tests.txt`：2项实际PG PASS，无skip，仅`zhijuan_dev08_review_20261005`。006迁移应用于此已授权fresh测试库；上传现有合成PDF经真实解析、存储、确认与get_for_generation成功。受信search来源及伪上传引用确认/生成均拒绝，历史记录可读。真实QUEUED取消或RECONCILING保留unknown与usage，counter和tool calls不变，无runtime启动。
- `direct-tests-initial.txt`保留原旧模式期望与夹具缺source的失败；适配夹具后未删除原安全负例。合成模板snapshot明确标upload；未修改真实验收模板或历史业务记录。
- 维护代码0文件超过200行；为职责边界将只读generation events拆为job_events.py，将search safe activity/mutation拆为worker_activity.py，保持原公开入口和历史私有helper导入面。不是压行凑数。

## 限制与交接

本代理未实测浏览器桌面/窄屏，root安排Astra在8018/3002以0新模型操作检查保存、刷新和禁用状态。root还会核对常用8000无活动任务后reload加载同一策略；本代理不写或迁移其数据库，不启动常用Worker，不处理无关3000的既有502。

prompt仍是教师输入数据，不能修改Hermes唯一框架、文件/角色隔离、预算、checker、审批或发布条件。题目正确性和教学适配仍按既有FAIL/REVIEW规则判定。搜索历史中的UNKNOWN不能因为当前关闭而当零用量或业务成功。没有因本轮mock离线证据宣称新的真实模型生成完成。

## Root全量检查后的夹具适配

Root首次最终baseline 695项出现9 errors、0 failures，全部是generation_accept_shared._generation_context提供的mock受信上传projection缺source_kind。仅在该合成upload夹具补明确source_kind=upload，未mock/放宽来源gate，原预算、锁、idempotency与plan断言全部保留。acceptance-fixture-regression.txt记录9项generation admission及7项新policy回归，共16项PASS。生产源码未变，无需reload；root quality-final原失败保留，最终全量由root重跑。
