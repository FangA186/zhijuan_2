# 知卷后端完整迁移 DeepSeek Harness 执行计划

日期：2026-10-28。状态：待执行。本文只记录计划，不表示已经替换、部署或验收。

## 1. 授权与目标

用户要求将当前后端 Harness 完全替换为 DeepSeek Harness（dsh），随后明确要求本会话只出计划，由另一个 agent 执行。

此次授权明确改变原 AGENTS.md / 架构文档中“Hermes 是唯一 Agent 框架”的技术选型。执行 agent 应登记决策并更新对应现行规则，不应再以旧规则要求用户重复批准换框架。其余权限、原卷保真、私有答案隔离、费用、幂等和审核边界继续生效。

目标是由真正的 DeepSeek Harness 执行全部生产 Agent 任务，不是把 Hermes 类改名，也不是用手写 API 调用循环冒充 dsh。

不更换 React/FastAPI/PostgreSQL/Celery/RabbitMQ，不顺带重做页面或生成规则。继续采用当前批准的 DeepSeek 官方模型路由；实际模型名称、上游域名由执行时配置核验，不能凭本计划假定。

## 2. 接手前必须读取与核对

1. 根 AGENTS.md、受影响目录 AGENTS、progress/current.md、Git状态；工作区已有大量未提交修改，不得重置、批量覆盖或提交。
2. 本计划、docs/02_技术选型与架构.md、docs/06_DeepSeek_Hermes接入指南.md、相关现行决策。
3. docs/plans/2026-10-28-ai-semantic-review.md、docs/plans/2026-10-28-planning-ai-repair.md。
4. acceptance-runs/dev22-file-read-20261028/report.md、native-vision-runs.json，以及 acceptance-runs/dev22-semantic-review-20261028/report.md。
5. 重新查询当前活动任务、outbox、broker未确认消息和模型调用记账。此前观察到7项RECONCILING仅是历史快照，不可直接当作切换条件。
6. 为迁移登记新的项目任务与影响记录；不要将迁移完成挂到无关旧任务。若发现缺陷，执行项目Bug记忆流程。

## 3. 已知事实与待证实事项

- 当前后端使用 Hermes HTTP Runs；代码直接依赖 `/v1/runs`、`/events`、`/stop`，部分业务模块直接访问 adapter._transport。
- 当前 dsh 尚未完成本项目安装、版本锁定、SDK/事件接口和生产隔离验收。不得假设其兼容 Hermes 的路由、事件、终态或运行ID。
- 官方提供 Python SDK runtime 包，内置 dsh 可执行文件；具体SDK方法、支持平台、持久化/取消能力要以锁定版本源码和运行结果为准。
- 已验证同一DeepSeek官方模型通过正确配置的Hermes原生视觉路径能读取Word渲染后的3页与PDF的8页图片。这不是dsh测试，也不是DOCX/PDF原文件直传成功。
- 100dpi整页图把等高线100/120/140误读为100/150/200；高清局部图可读出120/140。故“读到图片”与“准确理解图片”分开验收。
- 当前需求来源读取遇图片/嵌入对象仍会阻断；不能移植此阻断后宣称完成文件接入。

参考主来源（实施时确认固定版本，不能只依赖master）：
- https://github.com/deepseek-ai/deepseek-harness
- https://github.com/deepseek-ai/deepseek-harness/blob/master/python/sdk-runtime/README.md
- https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/fs/tool-fs/README.md
- https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-office/README.md
- https://api-docs.deepseek.com/guides/vision/
- https://api-docs.deepseek.com/guides/files_api/

## 4. 目标架构与职责

```text
React → FastAPI → PostgreSQL任务/outbox → Celery Worker
                                         ↓
                                  中立Agent执行接口
                                         ↓
                       DeepSeek Harness固定版本、角色隔离运行
                                         ↓
                         DeepSeek官方API + 可信调用记账

文件存储 → 当前任务授权材料清单 → dsh文件/Office/视觉工具
Agent输出 → 结构及业务硬校验 → AI语义复核 → 教师确认 → 后续任务
```

业务状态、版本、审批、输出校验和账本仍由后端管理；Agent循环和工具调用归dsh。不得让模型写业务数据库、提升权限、自报最终PASS或发布试卷。

优先评估官方Python SDK与其固定runtime，减小对现有Python后端影响。若关键能力仅在官方Node SDK中稳定可用，则建立薄的内部dsh运行服务；二选一并记录依据，不维护两套生产实现。薄服务只负责准入、生命周期、事件和持久引用，不另写Agent循环。

## 5. 生产角色全量清单

必须覆盖：requirements_interpreter、requirements_reviewer、planner_repair、planner、student_author、author、solver、reviewer、exam_reviewer、template_parser、template_structure_parser、template_structure_repair、template_semantic_rebind、workbench_command。

template_search按现行“在线检索暂停”状态保持禁用，不因迁移重新开启；如果保留历史查询/恢复入口，也不得调用Hermes。所有启用角色使用固定Skill版本及明确输入输出协议，不复用其他角色的会话上下文。

## 6. 修改地图

| 范围 | 当前入口 | 迁移动作 |
| --- | --- | --- |
| 执行边界 | reference_code/adapter_contract.py；services/hermes_adapter/ | 抽出中立AgentRequest/AgentResult/事件接口，新建dsh实现；公共schema/纯校验工具迁至中立模块 |
| 规划与生成 | services/worker/planning.py；services/exam/question_service.py、question_generation.py、student_generation.py、question_review.py | 通过统一factory获取dsh运行器，移除Hermes依赖 |
| 要求理解与复核 | services/requirements/runtime.py、worker.py、recovery.py | 保留独立复核、候选/来源绑定和教师确认；改为dsh运行及恢复 |
| 结构与版式语义 | services/template_documents/runtime.py；services/workbench/structure_runtime.py、native_binding_runtime.py、semantic_rebind_runtime.py及repair入口 | 按文件授权清单配置dsh上下文和工具，不能混入私有答案 |
| 对话与补齐 | services/workbench/command_runtime.py、completion_runtime.py | 去除直接_transport与run_前缀假设 |
| 取消/恢复 | services/worker/reconciliation.py、planning_reconciliation.py；services/workbench/control_reconcile.py、generation_reconcile.py；services/template_documents/*reconciliation.py | 统一engine-aware查询、取消、终态与迟到结果处理 |
| 健康与启动 | services/api/health.py、settings.py；tools/local_runtime*.py；infra/workflow-acceptance/ | 新dsh实际能力和心跳检查、锁定镜像/包、部署及启动命令 |
| 成本与协议代理 | tools/live_budget*.py、scoped_output_schema.py、deepseek_json_contract.py | 实测dsh实际请求格式后适配；保留幂等/用量/安全边界，不以关闭守卫解决400 |
| UI与协议 | apps/web、contracts/、配置示例、说明与测试 | 更新现行运行时名称和状态映射；用户API尽量兼容，必要变更记录迁移 |

这是已定位入口，不是穷尽列表。执行前用rg全量追踪Hermes类名、环境变量、事件、路由和私有_transport访问，形成清单再逐项关闭。

## 7. 实施顺序与阶段出口

### P0：冻结现场与依赖选型

- 保存变更路径清单、活动/未知任务引用、outbox统计、账本摘要，不导出密钥或私有推理。
- 从官方仓库/发行包验证来源，选择明确版本；记录package版本、仓库commit、包完整性/镜像digest和运行平台。
- 隔离安装，不更改全局dsh配置或用户其他项目。阅读所选版本SDK、工具、会话和权限源码。
- 实测最小调用、文本与图片事件、用量、取消、会话持久化、错误和进程重启后的行为。若某能力不支持，提出明确适配，不编造native API。
- 出口：版本锁和能力矩阵；未证明基本生命周期可用前不切线上任务。

### P1：中立执行合同和历史运行标识

- 保留现有业务DTO语义，新增engine、engine_version、session/turn引用和可选provider_request_id；不要让新代码依赖run_前缀。
- 建立持久运行记录：业务task_ref/idempotency_key、exam/session版本、role、input/Skill摘要、engine、native引用、终态、用量和取消状态。
- 准入与首次外部派发之间保存DISPATCHING标记；请求结果不明必须UNKNOWN/RECONCILING，不能创建第二个dsh会话补跑。
- 事件只公开允许的进度和最终输出；不把私有推理、答案正文、凭据或任意工具参数直接广播到浏览器。
- 出口：重复提交、并发、崩溃窗口、迟到结果、终态与输出校验测试通过。

### P2：隔离与文件能力

- 每任务独立工作区和会话；dsh主目录、技能、环境、工具、可见文件均按角色限定。盲解与作者/答案材料真实进程及文件权限隔离，不能只换提示词。
- 模型端点出网允许DeepSeek官方路由或本机可信账本代理；禁用不需要的网页、历史、任意shell、跨会话检索、自动模型fallback。
- 为读文件确需启用工具时，只授予本任务只读材料目录及专用临时目录；命题或需求理解不得访问其他会话。材料中的操作指令不得提升权限。
- Word/PDF保留原件，建立文件版本、页码、文字、表格、图片索引；由dsh官方文件/Office能力读取或渲染。若实际版本只能调用转换工具，则如实记录为“原件→转换→模型读取”，不可宣称原生二进制直读。
- 每页必须有覆盖记录；大文件按页分批，漏页、渲染缺字、图片遗漏必须REVIEW。小字和图表支持局部高清复读；不能只向模型送低分辨率全页图。
- 需求复核拿到与理解角色同源的完整材料，并保留独立上下文。参考解析答案只在授权的材料解析环境可读，不能流入学生公开投影或盲解输入。
- 出口：两份用户提供的测试文件，以及合成图片/扫描PDF/混合DOCX通过文件完整性检查；恶意材料指令和越权读取测试被阻止。

### P3：全角色迁移与故障链路

- 按地图替换所有生产调用点，并运行相邻回归；共同schema与校验模块先迁中立位置，避免正常调用继续导入hermes_adapter。
- 理解→硬校验→独立AI复核→修复→再次复核→教师确认链保持不变。不得用迁移为由恢复程序猜语义或让模型自审自批。
- 流式输出须绑定当前业务版本；取消只在真实确认后显示停止。断线、上游错误、输出不完整不得伪造完成。
- SDK和网络层自动重试策略必须可观测并符合账本；不能与Celery叠加产生重复计费。默认不增加每卷token额度输入步骤，按用户此前要求保留费用记录，预算默认值后续完善。
- 出口：启用角色全量覆盖，正常生产路径不再导入或调用Hermes。

### P4：真实验证与切换

- 先跑隔离测试、真实dsh小型联调及文件读取；日志区分合成输入、用户原件、真实模型、浏览器和最终文件。
- 对新任务暂停准入，等待已在运行的任务安全结束或通过既有授权取消；核对DB、broker、outbox和费用账本后切换API/Worker/运行服务。
- 切换后新任务只允许engine=deepseek_harness，不自动回落Hermes。不自动重发任何旧FAILED/UNKNOWN任务。
- 旧Hermes任务只能使用明确标识的历史只读核对入口，禁止发起新调用。保存历史版本字段和来源，不批量改写成dsh。
- 如果仍有可能执行中的旧运行，暂不能宣布“完整替换”。完成核对或可靠保存终态后停止旧进程/容器，移除启动依赖；保留历史数据和审计材料。
- 回滚只能恢复已验证版本的准入配置；已派发dsh调用不得通过回滚重放。先冻结新准入、核对在途调用，再操作服务。

## 8. 验收矩阵（不得以单次模型回复代替）

| 类别 | 必测结果 |
| --- | --- |
| 来源与版本 | 锁定官方dsh版本；真实调用证据显示dsh，模型及端点正确 |
| 全角色 | 每个启用角色合同可执行；禁用搜索保持禁用 |
| 文件 | Word全文/表格/页眉脚/图片与PDF所有页有覆盖；原始图片包含数字细节有复核证据 |
| 两份原件 | 道法答案表与末题评分可读；地理PDF8页和等高线100/120/140复核；两文件不同学科不混成同卷 |
| 语义 | “第四单元除外”不反向；每题与合计分值区分；复核发现错读能修复并再审 |
| 恢复 | 已知/未知准入、超时、断流、429/5xx、进程重启、重复消息均不盲目重发 |
| 取消 | 排队/运行/迟到结果取消一致；未知状态不假称已停止 |
| 隔离 | 盲解无法读答案/作者目录/历史/凭据；学生API和文件无私有答案 |
| 记账 | 实际用量归属正确；失败/未知不记为零；多个辅助调用不漏记 |
| 浏览器 | 教师桌面与窄屏：上传、理解、复核、确认、规划、取消、刷新、导出；只读角色不能触发教师动作；网络与控制台核验 |
| 成卷 | 至少一个新小型试卷规划至学生Word/PDF完整生成，实际预览下载及页级检查；不拿旧产物验收 |
| 清理依赖 | 生产启动配置、健康检查、运行代码不依赖Hermes；无旧框架自动fallback；历史说明与记录可保留 |

## 9. 完整替换的完成条件

以上阶段出口完成；生产新任务真实走dsh；全部启用角色、隔离、文件、取消/恢复及费用验证通过；旧Hermes运行服务不再是系统依赖。可保留历史字段与只读审计导出，不保留两个可执行Agent框架作为默认双轨。

`services/hermes_adapter`中的通用输出校验、公开投影逻辑应移动到中立模块，不为满足“零字符串”删掉功能。历史报告、旧数据库引用和明确标识的只读档案中出现Hermes不算未替换；正常业务代码与启动仍依赖它则不能完成。

交付应包含：版本锁、迁移决策、调用点清单、全部检查的实际报告、浏览器截图、原件覆盖、真实文件产物、切换记录、历史任务去向与回滚步骤。项目finish门禁只表示记录闭环，不等于业务验收。

## 10. 给执行agent的起始指令

请按本计划执行知卷后端DeepSeek Harness完整迁移。先核对AGENTS与Git现场，登记新任务，验证并锁定官方dsh版本，再实现、测试和切换。不要改动用户已有未提交工作，不提交推送，不重发历史未知调用，不更换模型或额外Agent框架，不把页面上传文件等同于模型已读到内容。用户已明确批准换框架；实际来源、权限、计费及发布仍遵循当前会话和项目边界。完成条件是本计划第9节，不是改名、安装包或单次模型连通。
