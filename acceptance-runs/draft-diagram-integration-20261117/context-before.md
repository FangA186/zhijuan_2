# 接手上下文 · DEV-25

## 必须先确认的边界
- 包含暂存、未暂存与未跟踪路径；有 --base 时加共同祖先到 HEAD 的改动。未读取 diff 正文。
- 显式路径与依赖的辅助结果，不是完整影响证明；未映射变化须人工补充，不能当成无影响。
- 本包只新增开发工具；生成上下文不等于执行任务或验收通过。
- 3886 个路径不在本任务声明范围内；若相关，先补映射或用 finish --path 明确核对。
- 未指定 --base：影响分析仅含工作区变化，不包含已提交的分支差异。
- 应补的应用/真实模型测试尚未实现：APP-CONTRACT, APP-E2E, APP-INTEGRATION, APP-RENDER, APP-SECURITY, LIVE-QUALITY

任务：先初稿后评分、点选编辑与客户定稿新流程；阶段 M1。
实际任务记录：IN_PROGRESS（来自 progress/work.yaml）。
Git HEAD：`5dca92dbc0623998aae37f8bffeb4d013e104879`；分支：`main`；比较基准：`未指定`。

## 前置任务状态
- DEV-09: IN_PROGRESS；查看实际证据，不能根据此标签代签。
- DEV-14: IN_PROGRESS；查看实际证据，不能根据此标签代签。
- DEV-21: IN_PROGRESS；查看实际证据，不能根据此标签代签。
- DEV-22: IN_PROGRESS；查看实际证据，不能根据此标签代签。
- DEV-24: IN_PROGRESS；查看实际证据，不能根据此标签代签。

## 相关 Bug 记忆（历史修复不是当前验收）
- BUG-20261103-003 [FIXED] 初稿未受参考题型层级及作答形式约束 → progress/bugs/BUG-20261103-003.yaml
- BUG-20261021-002 [FIXED] 结构任务已排队但本机worker和scheduler未注册导致始终未投递 → progress/bugs/BUG-20261021-002.yaml
- BUG-20261103-005 [FIXED] 空白版式模板占位编号被锁成新卷固定题量 → progress/bugs/BUG-20261103-005.yaml
- BUG-20261106-005 [FIXED] 定稿PDF未恢复原卷印刷栏、分栏页码与宋楷排版 → progress/bugs/BUG-20261106-005.yaml
- BUG-20261113-001 [FIXED] 材料请求受理即跳转设置且未等待当前解析结果 → progress/bugs/BUG-20261113-001.yaml
修 Bug 前运行 bug_memory.py search --task <任务ID> --query '<症状 关键词>'，未命中也保留检索记录。

## 任务实施步骤
1. P0核对调用链并建立新旧模式、内容评分、客户确认和产物版本合同及迁移计划。
2. P1实现无分值初稿生成、恢复和Word/PDF下载，保留多教材与全部来源。
3. P2实现稳定节点点选、只读提问、修改提案、应用撤销、CAS与依赖失效。
4. P3实现后置评分方案、独立评分项、小计附加分、合计诊断及人工处置。
5. P4实现客户确认、答题卡、教师答案评分标准及同版本文件套件。
6. P5执行定向回归、实际浏览器和文件验证，记录真实模型及独立验收边界。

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
- `progress/handoffs/DEV-25--ascii-question-numbering-20261116.yaml`：HEAD/分支差异=False；登记文件变化=False。
  摘要：Word题号英文标点加一空格完成；原创配图链路及转换越界仍有缺口
  下一动作：补齐原创配图资产链路；处理双栏选项和页码转换并WPS复验
  completed：["原位Word主号ASCII句点及小号ASCII括号，恰好一个半角空格；renderer升级。", "63测试、8子测试、构建/200行通过；实际PC下载和刷新复用，43个编号全部校验通过。", "核对初稿image=0；记录原创绘图资产链路未接通，不虚称导出漏图。", "Notion总览、DEV-25原卡及007/008已写后回读，指纹登记；finish记录门禁PASS。"]
  pending：["新题绘图及资产回填未接通；本轮未补图/重出题。", "BUG-20261116-008 OPEN：离线转换选项表格越界及页码异常；WPS未复验。"]
  failed_approaches：["原全角编号回归按新要求失败，更新期望但保留无重复编号检查。", "documents独立转换缺中文字体；项目字体配置转换恢复中文，但暴露表格越界，不宣称整卷排版通过。"]
  decisions：["用户要求题号英文标点加一格，只修改题号，不替换正文标点；不改生成内容、不调用模型。"]
  evidence_refs：["acceptance-runs/ascii-question-numbering-20261116/report.md", "acceptance-runs/ascii-question-numbering-20261116/change-impact.md"]
- `progress/handoffs/DEV-25--deferred-word-preview-20261116.yaml`：HEAD/分支差异=False；登记文件变化=True。
  摘要：新材料来源、子题和两行标题Word预览修复，实际下载及刷新复用通过
  下一动作：教师下载检查打印分页；PDF、WPS逐页及教学未测
  completed：["新流程冻结来源、单层子题、未改标题独立学科行兼容修复；renderer版本更新。", "64项测试、8子测试、构建与200行通过。", "实际1440PC教师预览下载COMPLETED，刷新零POST复用；控制台/HTTP错误0，无模型调用。", "Notion总览、DEV-25原卡和三条Bug已写后回读，Bug同步指纹已登记；finish记录门禁通过。"]
  pending：["WPS逐页分页、PDF、其他角色及教学未测；质量仍REVIEW。", "Notion历史全库覆盖缺口未全量补齐。"]
  failed_approaches：["旧来源解析422；修复后子题guard拒绝，再后两行标题拒绝，失败任务保留。", "默认pytest收集旧相对导入用例失败；使用importlib模式完整执行，未删除用例。", "用户Chrome无CDP、CUA超时，改独立Chrome for Testing，不关闭用户窗口。"]
  decisions：["用户明确指出Word预览失败，本轮仅非模型Word生成；保留源版本、哈希、旧答案、节点覆盖和权限校验。"]
  evidence_refs：["acceptance-runs/deferred-word-preview-20261116/report.md", "acceptance-runs/deferred-word-preview-20261116/change-impact.md"]
- `progress/handoffs/DEV-25--generation-style-ui-20261116.yaml`：HEAD/分支差异=False；登记文件变化=True。
  摘要：出题页按参考图改造：偏好按钮右置、AI建议饼图+可编辑风格行、具体要求、快速调整+发送、不限风格/采用建议；PC实测与测试通过
  下一动作：风格说明编辑入口、窄屏版式与计费动作未在真实页面触发；Notion 待同步。
  completed：["2026-11-16 出题页按参考图改造：偏好 textarea 与“让 AI 给建议”同行右置；新增 StyleSuggestionPanel（饼图+百分比标签、色块、名称/占比就地编辑、逐行删除、添加风格上限8、合计）；新增具体要求 textarea；快速调整+发送；右下不限风格/采用建议；底栏上一步/开始出题；移除旧长摘要、比例说明、查看与调整建议弹窗入口。", "PC 1440 实测：饼图1、标签4、风格行4、删除4、添加1、合计100%；改占比联动90%、添加/删除行数正确；开始出题禁用并带原因；溢出0、控制台0、失败请求0；未点击采用/发送/开始出题，未触发计费。", "新增 tests/frontend_style_suggestion.test.mjs 3项；受影响测试9/9、构建、200行门禁通过；全量前端459项37项既有失败与改造前同数。", "2026-11-16 复核补修：修正饼图标签位置/对比并加悬停动画（扇区高亮、标签放大、行/按钮过渡）；hover 复测 slice opacity=1、label scale=1.18；受影响测试9/9、构建、行数门禁通过。"]
  failed_approaches：["直接复用旧 StyleAdviceEditor 弹窗无法匹配参考图，改为页面内就地编辑。", "仅调整文本不改数据/交互会留下“只读行+弹窗”与目标图不符，已替换。"]
  decisions：["按用户目标图复刻版式；风格编辑就地完成，采用建议才写入服务端；具体要求仅作为 AI 调整建议的本地输入，不替代考试设置中的持久化要求。", "移除旧长摘要/说明弹窗以符合 2026-11-16 UI 克制要求；风格 description 保留但本页暂不编辑。"]
  evidence_refs：["acceptance-runs/generation-style-ui-20261116/report.md"]

## 优先读取的文件（不自动注入全部正文）
- AGENTS.md
- docs/project-map.md
- `AGENTS.md`：存在
- `docs/plans/2026-10-30-draft-first-paper-editor-handoff.md`：存在

## 目标文件：存在不等于已实现
- `services/draft_first/`：存在，先审查
- `tools/deepseek_json_contract.py`：存在，先审查
- `services/requirements/`：存在，先审查
- `services/workbench/`：存在，先审查
- `services/exam/`：存在，先审查
- `services/blueprint/`：存在，先审查
- `services/api/`：存在，先审查
- `apps/web/src/`：存在，先审查
- `contracts/`：存在，先审查
- `database/`：存在，先审查
- `skills/`：存在，先审查
- `tests/`：存在，先审查
- `docs/decisions/`：存在，先审查
- `acceptance-runs/draft-first-20261030/`：存在，先审查
- `services/draft_first/question_styles.py`：存在，先审查
- `services/draft_first/paper_delivery.py`：存在，先审查
- `services/draft_first/answer_template_upload.py`：存在，先审查
- `services/draft_first/answer_template_render.py`：存在，先审查
- `services/draft_first/visual_answer_template.py`：存在，先审查
- `services/draft_first/raster_reference.py`：存在，先审查
- `services/draft_first/artifact_fence.py`：存在，先审查
- `services/draft_first/input.py`：存在，先审查
- `services/draft_first/worker.py`：存在，先审查
- `services/draft_first/artifact_worker.py`：存在，先审查
- `services/draft_first/repository_artifacts.py`：存在，先审查
- `services/draft_first/repository_standard_layout.py`：存在，先审查
- `services/draft_first/repository_confirmation.py`：存在，先审查
- `services/draft_first/repository_read.py`：存在，先审查
- `services/draft_first/pdf_major_layout.py`：存在，先审查
- `services/draft_first/pdf_layout_binding.py`：存在，先审查
- `services/draft_first/template_grid.py`：存在，先审查
- `services/draft_first/render_template.py`：存在，先审查
- `services/draft_first/runtime.py`：存在，先审查
- `services/api/main.py`：存在，先审查
- `services/api/routes/workbench_answer_template_routes.py`：存在，先审查
- `services/api/routes/workbench_draft_delivery_routes.py`：存在，先审查
- `services/workbench/snapshot.py`：存在，先审查
- `services/workbench/snapshot_files.py`：存在，先审查
- `services/agent_runtime/contract.py`：存在，先审查
- `services/agent_runtime/skills.py`：存在，先审查
- `services/agent_runtime/validation/budget_receipt.py`：存在，先审查
- `services/agent_runtime/validation/final_payload.py`：存在，先审查
- `services/agent_runtime/dsh/prompt.py`：存在，先审查
- `services/hermes_adapter/runtime_factory.py`：存在，先审查
- `services/hermes_adapter/vision_input.py`：存在，先审查
- `services/hermes_adapter/adapter.py`：存在，先审查
- `services/hermes_adapter/run_request.py`：存在，先审查
- `apps/web/src/types/paperSetup.ts`：存在，先审查
- `apps/web/src/types/conversation.ts`：存在，先审查
- `apps/web/src/types/draftPaper.ts`：存在，先审查
- `apps/web/src/lib/apiDraftPaper.ts`：存在，先审查
- `apps/web/src/pages/conversation/PaperSetupOptions.tsx`：存在，先审查
- `apps/web/src/pages/conversation/usePaperSetup.ts`：存在，先审查
- `apps/web/src/pages/conversation/paperSetupOptions.css`：存在，先审查
- `apps/web/src/pages/conversation/DraftGuidanceCard.tsx`：存在，先审查
- `apps/web/src/pages/conversation/DraftRequirementsBrief.tsx`：存在，先审查
- `apps/web/src/pages/conversation/DraftRequirementsStage.tsx`：存在，先审查
- `apps/web/src/pages/conversation/WorkbenchFlow.tsx`：存在，先审查
- `apps/web/src/pages/conversation/useDraftPaper.ts`：存在，先审查
- `apps/web/src/pages/conversation/finalizeState.ts`：存在，先审查
- `apps/web/src/pages/conversation/FinalizeDownloads.tsx`：存在，先审查
- `apps/web/src/pages/conversation/FinalizeLayoutChoice.tsx`：存在，先审查
- `apps/web/src/pages/conversation/QuestionStyleSummary.tsx`：存在，先审查
- `apps/web/src/pages/conversation/DraftPaperStage.tsx`：存在，先审查
- `contracts/answer-template-visual-v1.schema.json`：存在，先审查
- `contracts/draft-spec-v1.schema.json`：存在，先审查
- `contracts/paper-setup-options-v1.yaml`：存在，先审查
- `skills/draft-author/SKILL.md`：存在，先审查
- `skills/answer-layout-reader/SKILL.md`：存在，先审查
- `tests/test_question_style_preferences.py`：存在，先审查
- `tests/test_answer_template_visual.py`：存在，先审查
- `tests/test_answer_layout_runtime.py`：存在，先审查
- `tests/test_answer_template_failures.py`：存在，先审查
- `tests/frontend_finalize_workflow.test.mjs`：存在，先审查
- `docs/decisions/2026-11-12-paper-setup-options.md`：存在，先审查
- `docs/decisions/README.md`：存在，先审查
- `services/draft_first/setup_state.py`：存在，先审查
- `services/draft_first/repository_setup.py`：存在，先审查
- `services/draft_first/repository_style_advice.py`：存在，先审查
- `services/draft_first/style_advice_worker.py`：存在，先审查
- `services/draft_first/legacy_guard.py`：存在，先审查
- `services/d

[CONTEXT_TRUNCATED] 已达到字符预算；完整上下文未全部展开。读取对应任务卡、交接和相关源码/测试后再改动。

