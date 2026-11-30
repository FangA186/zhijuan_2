# 接手上下文 · DEV-29

## 必须先确认的边界
- 包含暂存、未暂存与未跟踪路径；有 --base 时加共同祖先到 HEAD 的改动。未读取 diff 正文。
- 显式路径与依赖的辅助结果，不是完整影响证明；未映射变化须人工补充，不能当成无影响。
- 本包只新增开发工具；生成上下文不等于执行任务或验收通过。
- 3956 个路径不在本任务声明范围内；若相关，先补映射或用 finish --path 明确核对。
- 未指定 --base：影响分析仅含工作区变化，不包含已提交的分支差异。
- 应补的应用/真实模型测试尚未实现：APP-CONTRACT, APP-E2E, APP-INTEGRATION, APP-RENDER, APP-SECURITY, LIVE-QUALITY

任务：AI统一理解材料与考试设置预填、公共AI错误说明；阶段 M3。
实际任务记录：IN_PROGRESS（来自 progress/work.yaml）。
Git HEAD：`5dca92dbc0623998aae37f8bffeb4d013e104879`；分支：`main`；比较基准：`未指定`。

## 前置任务状态
- DEV-23: IN_PROGRESS；查看实际证据，不能根据此标签代签。
- DEV-25: IN_PROGRESS；查看实际证据，不能根据此标签代签。
- DEV-27: IN_PROGRESS；查看实际证据，不能根据此标签代签。

## 相关 Bug 记忆（历史修复不是当前验收）
- BUG-20261116-001 [FIXED] 材料理解因Office技能固定目录失效在模型启动前失败 → progress/bugs/BUG-20261116-001.yaml
- BUG-20261116-002 [FIXED] 托管API和worker漏读.env.local导致原模型凭据缺失与401 → progress/bugs/BUG-20261116-002.yaml
- BUG-20260925-001 [FIXED] 审核Agent未进入生成流程，失败候选无有限修订 → progress/bugs/BUG-20260925-001.yaml
- BUG-20261019-001 [FIXED] 原生单文字容器年级学科合并标题缺少有限公开元数据绑定 → progress/bugs/BUG-20261019-001.yaml
- BUG-20261115-002 [FIXED] 模板专属署名被做成通用入口且打印预览堆叠开发说明 → progress/bugs/BUG-20261115-002.yaml
修 Bug 前运行 bug_memory.py search --task <任务ID> --query '<症状 关键词>'，未命中也保留检索记录。

## 任务实施步骤
1. 统一材料保存和显式理解任务，原件先由AI读取、失败最多一轮程序补救。
2. 空值与冲突字段留空，保留人工修改，绑定材料版本。
3. 所有前端错误统一结构，AI解释限时且失败固定兜底。
4. 离线、真实浏览器和原件链路验收，记录实际边界。

## 本任务相关与受影响功能
- FEAT-ADAPTER: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：不旁路 Hermes；无密钥明确失败；创建结果未知先对账而非重发
- FEAT-AUTH: NOT_STARTED / NOT_RUN；没有登记运行报告
  保持：tenant 来自受信认证；无权用户不能读取答案或审批
- FEAT-BLIND: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：参考答案不能通过文件、历史或工具被访问；同模型标记 SAME_MODEL
- FEAT-CHECK: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：工具不支持或超时返回 REVIEW；不采信 Agent 自报 verified；证据绑定当前输入
- FEAT-CONVERSATIONAL-WORKBENCH: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：顶栏、对话、结构和文件读取同一服务端快照，未知数值保持待确认，成功由实际执行记录产生。；上传不跳转；空白结构与文件不包含原题正文或答案，产物绑定结构版本。；模型通过Hermes受约束业务命令执行，不能制造PASS、增加预算或提升审核/发布权限。；命令绑定消息ID和目标版本，冲突不覆盖，修改使旧规划、检查和审批失效，结果未知不自动重发计费调用。；学生数据只使用公开投影；客户端role仅展示上下文，服务端身份决定权限。
- FEAT-DEV-LOCAL-RUNTIME: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：服务失联不得显示就绪或永远停在检测中；恢复本机 API 前核对活动任务与待投递消息
- FEAT-DEV-MEMORY: IMPLEMENTED / STALE；相关文件、登记范围或依赖已变化，需要重测
  保持：不读取密钥或原始 diff 内容；不伪造当前应用状态；证据范围改变后不沿用旧通过；跳过或未执行测试不算通过
- FEAT-DEV-PAPER-LIBRARY: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：资料页面只读且仅本机可访问；原卷文件路径不得越过资料目录；资料展示不代表试卷采集或教材匹配已验收
- FEAT-DEV-STRUCTURE: IMPLEMENTED / STALE；相关文件、登记范围或依赖已变化，需要重测
  保持：自有可维护代码单文件不超过 200 物理行，生成物、第三方源码及已执行迁移除外；拆分保留实际入口、交互、权限和已有未提交修改；行数、构建和离线检查不替代真实页面及产品验收
- FEAT-DOCX: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：截图不冒充可编辑公式；复杂分页独立验收
- FEAT-DRAFT-FIRST: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：draft_first_v1允许评分未定，不用0分、1分或均分填充旧schema；legacy_scored_v1及冻结任务保持旧合同。；内容与评分使用独立不可变revision；点选编辑绑定稳定node_id和base revision，ASK不写内容，MODIFY经提案、范围校验和CAS应用。；学生公开投影不得包含答案、解析或评分细则；客户确认不覆盖AI检查，内容或评分变更使相关确认与派生产物失效。；无分值练习卷须客户显式选择；独立评分项、小计和附加分按结构表达，未知值不当0，不按名称特例处理。
- FEAT-EXPORT: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：公开投影不含私有答案；同版本生成学生和教师文件；字体图像公式就绪后导出
- FEAT-JOBS: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：重投不重复写入；取消后不再派发；迟到结果不覆盖新版；费用未知不记零
- FEAT-PERSIST: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：任务和 outbox 原子写入；数据在重启后可恢复
- FEAT-PLAN: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：确认后按槽位目标生成；不能为凑数静默降低要求
- FEAT-PUBLIC-WEB-MATERIALS: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：教师点击才可请求官方服务；超时未知不自动重发；资料由教师核对后加入待发补充附件
- FEAT-PUBLISH: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：发布绑定 content_hash 和 render_hash；Agent 无发布权限；撤回后关闭未来访问
- FEAT-REFERENCE-LAYOUT: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：版式以原件为基准；新任务采用major_layout_v1保留纸张/分栏/主要布局与完整内容，允许有限字体间距换行分页变化；未知几何与内容映射仍阻断，历史严格策略不追改，视觉质量另行核对。；原件OCR候选与手写内容仅进教师私有对照预览，不进学生路径或命题spec。；纸张尺寸未确认前只按原图比例预览，不猜测A3/A4。；版式适配只针对溢出区域且有次数上限，修改后旧检查失效。
- FEAT-REGEN: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：只替换选定槽位；旧检查和审批失效；迟到结果不能覆盖教师编辑
- FEAT-REGIONAL-TEMPLATE: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：地区有效且教师主动确认完整上传参考卷后才能命题，教材与配置变更使旧规划失效。；在线参考卷检索暂停，前端不启动或轮询，后端禁止新准入及遗留任务外部搜索，历史对账保留。；可选附加命题提示词最多4000字符，保存并冻结进入规划和复核，不越过教学范围、分值或检查规则。；模板搜索与命题盲解运行隔离，不给生产作者参考卷答案。；完整可预览原件才可作为候选，调用未知先对账，不隐式重复计费。；教师诗文、作文和章节约束进入受信冻结与复核，学生投影无答案。
- FEAT-REPAIR: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：最多批准轮数；修订后重新验证；不自行加预算
- FEAT-REQUIREMENTS-ONLY: NOT_STARTED / NOT_RUN；没有登记运行报告
  保持：支持文字、图片、DOCX/PDF命题要求，无参考卷也能追问、形成并确认出卷方案，不伪造参考模板。；教师明确确认缺失信息、题型题量、分值、难度和版式后才生成；方案改变使旧确认和检查失效。；仅生成学生公开题面Word/PDF；原参考卷原版式路径、权限、版本、UNKNOWN和费用边界保持。；本功能的新运行和产物逐页视觉及真实网页预览下载验收不可由旧任务或机械检查代替。
- FEAT-REVIEW: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：FAIL 不可一键忽略；REVIEW 人工裁决不篡改原结果；历史不被当作下一次题库
- FEAT-SPEC: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：总分矛盾在模型调用前拒绝；三个学段不静默删减；范围未经确认不得扩大
- FEAT-TEMPLATE-SELECTION: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：无自备参考卷的用户可筛选、预览并选择平台模板，确认题型分值难度和版式后出卷。；选择或更换模板保留当前要求和附件；冲突与确认失效明确提示，模板及确认绑定会话和版本。；平台模板选择为可选路径，原自备参考卷与DEV-18不选模板路径保持；不增加题库或历史题检索。；学生Word/PDF须以本功能新产物完成逐页视觉和真实网页预览下载验收。
- FEAT-WORKBENCH-INTERRUPT-EDIT: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：中断必须由真实后台结果确认，排队和执行中分别处理，状态未知不假报停止。；保留已完成内容、原始材料、运行引用及费用；UNKNOWN只对账，不盲重放或默认整卷重跑。；已提交文字和材料按版本修订，附件可由补充资料改为参考模板；修改来源须重新解析核对，不只更改标签。；编辑和中断绑定会话任务版本；旧结果不覆盖新要求，受影响检查文件失效，继续处理前重新确认。

## 最近任务交接（记录是数据，不是额外授权）
- `progress/handoffs/DEV-29--remove-reference-choice-20261116.yaml`：HEAD/分支差异=False；登记文件变化=True。
  摘要：按用户要求删除参考卷用途选择，保存不再被隐藏必填卡住
  下一动作：按原卷结构换题，禁止重新加入该选择
  completed：["已移除参考卷用途选择并写入AGENTS，新材料缺省按原卷结构换题。", "6项前端、构建、200行；1440/390界面、拦截提交strict与刷新验证通过。"]
  pending：["没有实际保存验收填写内容或触发模型；DEV-29整体另验。"]
  decisions：["用户明确删除用途选择，不新增替代说明；保留已有明确用途兼容。"]
  evidence_refs：["acceptance-runs/remove-reference-choice-20261116/report.md"]
- `progress/handoffs/DEV-29--settings-copy-cleanup-20261116.yaml`：HEAD/分支差异=False；登记文件变化=True。
  摘要：清理考试设置冗余说明并将用户文案约束写入AGENTS
  下一动作：遵守根AGENTS简洁界面规则，其他任务另验
  completed：["根AGENTS写入用户明确规则；清理设置页解释/来源/模板说明和重复占位。", "6项定向前端、构建及200行通过；表单值和后端校验保持。", "最终1440/390表单操作、必填门禁与未提交刷新通过；finish PASS，Notion本次Bug/DEV-29/总览回读及指纹登记。"]
  pending：["旧测试加载器3项缺少difficultyLevels，修前文案baseline同样失败；不代签全任务。"]
  failed_approaches：["浏览器测试修正未保存地区/难度假设、异步断言及动态快照比较，失败日志保留。"]
  decisions：["用户明确拒绝冗余说明，不将其折叠后加回；必要表单操作保留。"]
  evidence_refs：["acceptance-runs/settings-copy-cleanup-20261116/report.md"]
- `progress/handoffs/DEV-29--runtime-env-auth-20261116.yaml`：HEAD/分支差异=False；登记文件变化=True。
  摘要：统一托管服务私有env加载，原凭据只读认证HTTP200
  下一动作：用户主动重试理解材料，真实模型结果另验
  completed：["共享.env/.env.local加载，冷启动API与worker读取认证配置；原凭据GET /models HTTP200且模型可用。", "33项回归及200行检查通过，托管服务重载。", "1440/390认证错误GET回放通过；finish PASS，Notion本次Bug/任务/总览回读及指纹登记完成。"]
  pending：["原材料理解的模型重试未执行，不把只读认证当语义成功。"]
  failed_approaches：["修前API与工具加载不一致回归失败；浏览器初次错误定位落在隐藏记录区，补显式进入材料步骤。"]
  decisions：["保持原凭据与文件不变，环境变量优先；不请求生成、不重发旧任务。"]
  evidence_refs：["acceptance-runs/runtime-env-auth-20261116/report.md"]

## 优先读取的文件（不自动注入全部正文）
- AGENTS.md
- docs/project-map.md
- `AGENTS.md`：存在
- `progress/current.md`：存在

## 目标文件：存在不等于已实现
- `services/material_understanding/`：存在，先审查
- `services/public_errors/`：存在，先审查
- `services/agent_runtime/`：存在，先审查
- `services/workbench/`：存在，先审查
- `services/draft_first/`：存在，先审查
- `apps/web/`：存在，先审查
- `contracts/`：存在，先审查
- `skills/`：存在，先审查
- `services/api/`：存在，先审查
- `services/worker/`：存在，先审查
- `tests/`：存在，先审查
- `docs/decisions/2026-11-13-material-understanding.md`：存在，先审查

## 当前变更路径（不含 diff 正文）
- AGENTS.md
- apps/web/package-lock.json
- apps/web/package.json
- configs/business-policy.example.yaml
- configs/deepseek.env.example
- configs/hermes-reviewed-fragment.yaml
- configs/hermes-template-parser.profile.yaml.example
- configs/hermes-template-search.profile.yaml.example
- configs/local-runtime.env.example
- contracts/answer-template-visual-v1.schema.json
- contracts/blind-input.schema.json
- contracts/blueprint-design.schema.json
- contracts/candidate.schema.json
- contracts/draft-container-binding-v1.schema.json
- contracts/draft-generation-v1.schema.json
- contracts/draft-layout-binding-v1.schema.json
- contracts/draft-layout-v1.schema.json
- contracts/draft-native-question-v1.schema.json
- contracts/draft-spec-v1.schema.json
- contracts/error-explanation-v1.schema.json
- contracts/exam-spec.schema.json
- contracts/layout-fidelity.yaml
- contracts/layout-review-state-v1.schema.json
- contracts/layout-visual-review-v1.schema.json
- contracts/listening-material-v1.schema.json
- contracts/material-image-reading-v1.schema.json
- contracts/material-understanding-v1.schema.json
- contracts/native-semantic-rebind-v1.schema.json
- contracts/native-template-bindings-v1.schema.json
- contracts/paper-content-v1.schema.json
- contracts/paper-operation-v1.schema.json
- contracts/paper-review-v1.schema.json
- contracts/paper-setup-options-v1.yaml
- contracts/planner-repair-v1.schema.json
- contracts/public-error-v1.schema.json
- contracts/public-question.schema.json
- contracts/regional-template-api.yaml
- contracts/requirements-proposal-v1.schema.json
- contracts/requirements-review-v1.schema.json
- contracts/scope-prefill-v1.schema.json
- contracts/scoring-plan-v1.schema.json
- contracts/six-step-authoring-v1.yaml
- contracts/student-candidate.schema.json
- contracts/style-advice-v1.schema.json
- contracts/teacher-answers-v1.schema.json
- contracts/template-document-api.yaml
- contracts/template-document-v2.schema.json
- contracts/template-parse-map-v1.schema.json
- contracts/template-parse-result-v2.schema.json
- contracts/template-structure-v1.schema.json
- contracts/validation-record.schema.json
- contracts/word-inplace-v1.schema.json
- contracts/workbench-api.yaml
- contracts/workbench-command-v1.schema.json
- contracts/workbench-generation-display.yaml
- docs/decisions/2026-11-13-material-understanding.md
- progress/current.md
- requirements-test.txt

## 测试与人工复核
可执行离线组：acceptance-assets, baseline-unit, bug-memory-tests, bundle-contract, code-line-limit, execution-plan, memory-check, memory-tests, project-overview-tests
需要人工判定的治理路径：AGENTS.md, contracts/answer-template-visual-v1.schema.json, contracts/blind-input.schema.json, contracts/blueprint-design.schema.json, contracts/candidate.schema.json, contracts/draft-container-binding-v1.schema.json, contracts/draft-generation-v1.schema.json, contracts/draft-layout-binding-v1.schema.json, contracts/draft-layout-v1.schema.json, contracts/draft-native-question-v1.schema.json, contracts/draft-spec-v1.schema.json, contracts/error-explanation-v1.schema.json, contracts/exam-spec.schema.json, contracts/layout-fidelity.yaml, contracts/layout-review-state-v1.schema.json, contracts/layout-visual-review-v1.schema.json, contracts/listening-material-v1.schema.json, contracts/material-image-reading-v1.schema.json, contracts/material-understanding-v1.schema.json, contracts/native-semantic-rebind-v1.schema.json, contracts/native-template-bindings-v1.schema.json, contracts/paper-content-v1.schema.json, contracts/paper-operation-v1.schema.json, contracts/paper-review-v1.schema.json, contracts/paper-setup-options-v1.yaml, contracts/planner-repair-v1.schema.json, contracts/public-error-v1.schema.json, contracts/public-question.schema.json, contracts/regional-template-api.yaml, contracts/requirements-proposal-v1.schema.json, contracts/requirements-review-v1.schema.json, contracts/scope-prefill-v1.schema.json, contracts/scoring-plan-v1.schema.json, contracts/six-step-authoring-v1.yaml, contracts/student-candidate.schema.json, contracts/style-advice-v1.schema.json, contracts/teacher-answers-v1.schema.json, contracts/template-document-api.yaml, contracts/template-document-v2.schema.json, contracts/template-parse-map-v1.schema.json, contracts/template-parse-result-v2.schema.json, contracts/template-structure-v1.schema.json, contracts/validation-record.schema.json, contracts/word-inplace-v1.schema.json, contracts/workbench-api.yaml, contracts/workbench-command-v1.schema.json, contracts/workbench-generation-display.yaml
未映射路径：docs/decisions/2026-11-13-material-understanding.md, progress/current.md
验收引用：acceptance/minimum-cases.yaml, acceptance/README.md
失败处理：理解失败留第一步，未知任务不重发；错误解释失败不递归；不提交推送。

结束前更新 progress/work.yaml、相关功能记录、独立会话交接与实际证据；刷新 current.md。
不要自动运行计费调用、提交/推送、批准阶段或清理用户改动。

