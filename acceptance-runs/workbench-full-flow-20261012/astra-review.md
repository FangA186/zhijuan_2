# Astra 独立验收：独立会话对话式整卷流程

日期：2026-10-12（Asia/Shanghai）  
任务：DEV-09；范围为当前独立会话规格→模板确认→规划→整卷生成→文件登记与读取，保持对话交互、不新增流程按钮。  
**当前结论：初始付费前代码预验收 GREEN；真实对话式整卷试验已开始，但仍为 IN_PROGRESS，尚未签署整卷 PASS。** 实际试验暴露的环境、命令合同与参数形状失败见后续记录；不将修复后复用已完成提案说成首次通过，也不将前轮结构解析成功当成本轮整卷完成。

## 授权与执行边界

用户授权由父代理登记于 authorized-requirements.json：九年级人教版，其他参数受委托选择；5道听力选图可同分值改为文字选择；仅文字题及教师听力稿，不生成音频。目标为76题、120分、90分钟，具体教材/范围/地区以该登记为准。

本独立验收者只读公开源码与安全记录；未读取凭据/.runtime/原卷/完整模型输出或私有推理，未访问数据库、调用模型或触发生成。真实教师指令和付费调用由父代理在代码阻断关闭后执行，浏览器操作等待部署通知及所有权协调。

## 预验收发现

### FULL-REVIEW-01 / P1：已消费生成授权可被下一条消息复用

`services/workbench/generation_reconcile.py` 完成整卷后将 workflow.stage 设为 completed，但保留 authorization。`services/workbench/generation_workflow.py` 的 advance 只在部分字段变化或确认路径清除旧授权；当配置未改变且旧 confirmed_template 仍有效时，下一条没有生成授权、甚至明确否定生成的消息仍能沿旧 authorization 调用 PlanningService.start，使用新的 command_id 开始另一轮计费工作。

独立纯 fake 复现（禁 dotenv、DATABASE_URL为空、psycopg.connect设为禁止；规格/目录/模型/规划均使用内存 fake）：旧 workflow.stage=completed、authorization=old-consumed-command，当前 args.authorize_generation=false，teacher_text=“不要生成试卷，先解释规格”。实际 advance 返回 PENDING，PlanningService.start 调用次数为1。此复现仅测真实授权控制流，未请求模型或数据库。

最小关闭条件：完成/已终止运行的旧授权不能作为新运行授权；明确负向生成意图应撤销待用授权。可保留尚未执行、等待补齐规格的授权延续，但不得跨已完成运行复用。追加 completed/failed旧授权 + 非生成/否定消息 的直接回归，以及合法首次授权仍可推进的回归。

### FULL-REVIEW-02 / P2：待对账工作流退出调度且永久忙碌

`generation_reconcile._planning` 和 `_render` 遇到底层 RECONCILING 会把 workflow.stage 改为 reconciling；`WorkbenchUploadRepositoryMixin.pending_generation_workflows` 的 SQL 只选 planning/generating/rendering，主 reconcile 分派也没有 reconciling 分支。因此底层既有任务后续即使经只读对账变成 COMPLETED，工作流也不会继续登记或推进；同时 workflow_busy 把 reconciling 视为忙碌，阻止新的消息、上传和撤销。

最小关闭条件：保留原阶段并标记未知，或根据已绑定 plan_id/generation_job_id 让 reconciling 继续进行有界只读状态核对。不得以修复为由重新提交同一未知模型调用。用 fake 证明底层 UNKNOWN→COMPLETED 后只推进一次且不会新增同阶段模型请求。

## 第一次限定再复核

已重新读取最终候选代码：completed/failed/blocked 入口会清除旧 authorization，完成和失败落库也消费授权；明确“不要生成试卷”可清除 pending authorization。reconciling 已加入查询和按既有 plan_id/generation_job_id 分派，仍未知时不再次写版本、不提交新模型调用。主要路径修复成立。

仍待补齐的同根边界：

- 纯函数实测 `negative_generation_request('先不生成，先解释规格')` 仍为 False，因否定正则要求宾语。处于 specification/ready 的旧待用授权仍可能在补资料后继续付费；需覆盖“先不生成/暂不出卷”等省略宾语短句，同时保留“不要再加按钮，生成试卷”“不生成音频”的兼容。
- 对账中的生成任务完成后若本地渲染失败，异常分类的 baseline stage 为 reconciling，当前 is_render 只含 generating/rendering，会错误写 failed_stage=planning；需以已绑定 generation_job_id 正确识别，以保留不调用模型的文件重试。

父代理发现的旧模板兼容问题已读取修复：确认前从当前会话已保存 raw structure 与已保存 source bundle 重新建立当前 canonical 投影，恢复 total_score_source/source_kind；不调用解析模型、不改写 raw structure，明确图片→文字调整后仍保留逐题分值。九项来源未知保留为记录，其中版式/标题/时长等可由新规格独立选择的项为非阻断，题型/分值/材料引用等关键未知仍阻断。父代理报告真实隔离 PostgreSQL 的旧 canonical 回归通过，并断言 raw 未变、另一会话未受影响；本独立验收者未访问数据库或重复测试。

第二次限定复核确认：新增 `_BARE_NEGATIVE` 已使“先不生成/暂不出卷”撤销 pending authorization，且“不生成音频”和“不要再加按钮，生成试卷”不误撤销；对应纯函数独立检查通过。`reconciling + generation_job_id` 的异常现按 rendering 分类，保留本地文件重试，相关 fake 已核读。

第二次复核曾发现最后同根不一致：当时 explicit_generation 仍仅使用旧否定正则，冲突句可先撤销再授权。此失败事实保留；最终修复与关闭依据如下。

## 最终付费前关闭结论

- **FULL-REVIEW-01：CLOSED / GREEN。** 最终重新读取的 explicit_generation 已直接调用 negative_generation_request，授予和撤销共用同一否定判定。独立纯函数检查：“先不生成，等我确认后生成试卷”授权为 False；“生成试卷，不生成音频”和“不要再加按钮，生成试卷”均为 True。结合先前已核对的终态授权消费及 pending 授权撤销，原有缺口关闭。
- **FULL-REVIEW-02：CLOSED / GREEN。** reconciling 已纳入调度并按既有任务 ID 只读核对；未知时不重复写版本或准入。reconciling+generation_job_id 的本地渲染异常按 rendering 归类，保留仅重建文件、不调用模型的恢复方式。
- **旧模板实际形状兼容：GREEN。** 已核对重新投影路径及原始结构/分值/来源语义保留；父代理提供的隔离 PostgreSQL 旧 canonical 回归通过，未用全新模板 fixture 冒充旧现场兼容。

父代理随后报告在新进程运行 helper/reconcile/session boundary 共15项通过。独立验收者只补查最后一行及三个纯函数断言，没有重跑旧测试集，也没有模型/数据库/浏览器动作。预验收绿色只表示目前未发现需要阻止受控真实试验的代码问题；最终必须再核对本次76题真实任务、学生卷与教师听力稿、SSE和桌面/窄屏页面。

## 真实试验中的后续失败与限定复核（进行中）

以下现场事实采用父代理安全诊断/本目录 report.md，独立验收者未读取原始模型输出或数据库：

1. 首次真实UI消息在准备阶段因本地库缺少现有007迁移而失败，未调用模型；父代理应用已有增量迁移并保存旧结果保持的回读。
2. 后续 native run_e85821fb42d34b0ab26a3341804178e0 完成，ledger889为SUCCEEDED、26814 tokens；旧final_payload的第二操作白名单遗漏advance_workflow，造成误拒。独立读取修复确认：改为复用同一workbench-command-v1合同，未知操作/额外字段/缺字段及非对象arguments继续拒绝；已完成提案只GET重解码，没有再次计费。
3. 复用提案进入业务校验后，因Unit1—3被当作册次而REJECTED。真实教材目录校验没有放宽；父代理随后通过自然语言澄清初三、上册、单元范围和词表页，没有注入隐藏ID/规格JSON。Luna补充Skill语义及english_config说明；模型提供的sections不采纳，冗余总分只在与可信模板完全一致后接受，冲突仍拒绝。
4. 再次native完成提案的外层JSON合法，ledger890为SUCCEEDED、28425 tokens，但arguments_json出现ExtraData：完整前缀对象后错误多闭合一个对象，尾部为三个已知布尔flags，同时english_config误置根层。原失败保留，未据此启动规划或再次请求模型。

对第4项提出的有界规范化，独立设计判断无固有安全阻断，实施须限定advance_workflow：先strict解析，仅ExtraData且完整前缀对象+仅已知boolflags的严格完整尾对象可合并；不允许键覆盖/重复键、其他尾随或截断/引号修复。顶层english_config仅迁入已有dict changes且无同名字段，不添加值。规范化后的arguments须贯通decode与execute，继续执行真实教师文本授权、允许字段、教材词表、模板和总分校验。实际实现与拒绝边界回归仍待后续复核，此设计判断不等于实际整卷成功。

### 第4项规范化实现复核：GREEN

已独立读取最终 `services/hermes_adapter/workbench_arguments.py`、final_payload、schema_validator 和 `tests/test_workbench_argument_envelope.py`：

- JSONDecoder 使用 object_pairs_hook 拒绝重复键，包括嵌套对象；正常JSON仍先按正常路径解析。
- 仅 advance_workflow 的 ExtraData 进入修复；前缀根对象仅允许 changes/english_config，尾部必须完整解析且键集合恰好为 confirm_template/authorize_generation/retry_render，值必须严格为 bool。两部分键集合不重叠。
- 不补字符串、括号尾部或缺失flags，不接受截断、未知flag、非bool、重复flag和任意尾随内容。其他operation不应用此修复。
- english_config 只在自身与已有changes均为对象且changes没有同名字段时迁移；不合并冲突值、不填业务值。final_payload回写规范化后的arguments_json，实际command_worker继续解析同一份已规范化数据。
- 已核读真实 decode→_execute_result 的执行参数spy回归，以及反例拒绝测试。父代理报告该组连同final_payload共8项通过；独立验收未重复模型或数据库调用。

此实现无新安全阻断，可在父代理已核对的当前session/spec_revision围栏下复用原completed提案进入既有execute。参数规范化只修复明确的序列化边界，仍须接受原有教师文本授权、允许字段、真实教材/词表、模板和分值校验，不等于整卷生成成功。整卷结果仍为IN_PROGRESS。

## 真实生成及浏览器中间检查点

父代理保留了旧upload缺corrections_version的v18拒绝，随后使用仅补缺失默认0、保留已有值的兼容修复复用同一completed提案。实际模板确认与规格建立后进入规划；本节不把此前失败改写为首次成功。

独立只读API在 `2026-10-12T03:55:07Z` 看到会话v21、workflow=generating，规划 `e0b2f2c5-7ee8-4f52-9695-0084335af70e` 已推进到真实生成job `e0e72a9b-f6f0-4320-8695-7d28253a3ead`：19组/76叶子题，已完成5题，尚无generated文件。没有点击规划/生成按钮或发送新消息。

因用户原标签由父代理浏览器会话持有，经其明确许可创建同URL独立只读标签1595130688，原标签1595130245保持不动。桌面和375×667窄屏已见真实生成反馈、当前组/角色阶段、计时及发送禁用，生成文件标签为空而非复用旧空白模板。已保存 `astra-generating-desktop.jpg`、`astra-generating-narrow-current.jpg` 和安全DOM观察 `astra-browser-observations.json`。

父代理在运行期间受控重载API以加载更细阶段反馈；窄屏出现过“请求失败 (500)”，证据 `astra-generating-narrow.jpg`。API恢复200后只点击了一次“重新读取工作台状态”，错误消失、读到6/76；这次受控服务重载与恢复不能声称零断连。

### FULL-REVIEW-03 / P2：显式刷新后 SSE 未重建（CLOSED）

真实页面在受控断连后被观察到停滞：`04:00:58Z` 的无刷新DOM仍为6/76、第3组、最近更新11:57:52；独立API `04:01:16Z` 已为7/76、第4组、task_version350、updated_at=04:01:15Z。页面只有本地耗时继续增长。失败截图为 `astra-sse-stale-after-refresh.jpg`。

根因是 useConversation.ts 的 events.onerror 关闭EventSource，而显式load成功后，如果session/task id/status/workflow.stage均不变，useEffect不会重新运行。因此“重新读取工作台状态”只恢复一次快照，未恢复后续事件订阅。最小修复应在显式load成功时触发事件连接重建，不应让每个SSE刷新递归重建；不得通过重发用户指令或模型任务恢复。已通知父代理，实时反馈恢复项暂未通过。

修复后独立读取代码：显式load成功增加subscription，并将其加入订阅effect依赖；SSE自己的refresh不增加该计数，因此不会递归重建连接。Sol报告针对性测试/build通过。

旧页面在新增hook的Vite热更新后出现过React“Should have a queue”组件边界错误，已保存 `astra-reconnect-hmr-error.jpg`。仅刷新自有验收标签加载新版本后正常渲染，未复发；原失败事实保留，不称为全程无错误。

375×667真实重连复核：点击一次“重新读取工作台状态”后，CDP只读Network事件捕获新GET `/sessions/e20db5f3-f312-5238-8e12-7565759cca9d/events`，requestId=`2400.576`、type=EventSource、HTTP200；随后收到 `snapshot` 事件 version=22，并自动发起session GET（HTTP200）。完整限定网络元数据存于 `astra-reconnect-network.json`，没有保存请求headers/凭据或模型正文。固定待对账状态无需被人为修改来证明订阅建立。

恢复截图为 `astra-reconnect-narrow-pass.jpg`：真实状态RECONCILING，7/76小题，发送禁用。此项 **CLOSED / PASS**，只读刷新可恢复后续订阅；没有触发任何模型调用或任务重发。

## 当前真实整卷状态：仍未签收

父代理最新安全诊断：生成job仍为 `e0e72a9b-f6f0-4320-8695-7d28253a3ead`，已保存7/76；slot004的author repair2遇到HTTP502 upstream_result_unknown，reservation913为UNKNOWN且无usage。父代理未重发未知调用，整卷停在RECONCILING，最终学生卷/教师听力稿尚未验收。本次不把7道题或已关闭的SSE问题称为完整流程PASS。作者空元数据与严格输出合同的兼容修复另待其最终实现及安全恢复决策后复核。

## 作者空元数据规范化限定复核：PASS

已独立读取 `services/hermes_adapter/author_output.py`、final_payload作者分支与 `tests/test_author_output_normalization.py`。规范化只做以下变换：从受信request中取得冻结output_skeleton；按骨架内唯一local_id定位；只有该骨架节点没有material_group_id字段，且候选同ID节点的该字段严格等于空字符串时，才删除该多余空字段。使用deepcopy，不改原候选或骨架。

骨架已有共享材料组绑定的parent/child、未知local_id、骨架重复local_id均不改；非list children保留供后续Schema拒绝，不“修成”合法结构。不会填写或猜测组ID，不改private答案/听力稿、题干、分值或其他内容。接入仅在author角色，规范化后仍执行原candidate schema和下游规则/盲解/审核流程。

已核读6项纯fake测试，涵盖原始/作用域包装请求、共享parent/child、ID不匹配、骨架重复ID、异常children和原对象保留。父代理报告该组通过，独立验收未再次请求模型或读取原输出。

`author-normalization-readback.json` 记录父代理仅GET既有 `run_6bfd905044664c84b049e4d92f11edea` 的重解码：原错误为public.material_group_id的minLength；仅删除受信骨架中本应缺省的空字段后shape有效，答案未变；新增模型请求0，未把候选保存进job，题目正确性未验证。该证据用于确认格式兼容根因，不用于绕过reservation913的UNKNOWN或宣称本题/整卷已完成。

结论：此规范化本身无安全阻断。当前仍为RECONCILING、7/76保存、费用未知记录保留；另开验收批次尚未获得用户答复，不能推定授权或自动重发。

## 已核对的直接实现边界

- store_for_exam 按独立 exam_id 构造状态；规格、蓝图、PlanningRepository 的目标草稿锁及任务命名空间均携带目标 exam_id，不沿用全局 current。
- 模板选择从受信 store 刷新，规划/生成准入及文件登记前检查授权规格 revision、模板版本与确认 ID；GenerationJobService.accept_job 对同一spec_revision+plan_hash复用既有任务。
- 工作台消息准入、上传/撤销路径保留活动任务/工作流拒绝和会话版本围栏；新能力通过对话命令推进。
- 学生文件渲染只取 candidate.public；听力稿取 private.listening_script 并单独登记 teacher_listening 文件。盲解仅将允许的朗读材料加入公开题面输入，不传 private.answers/rubric。
- 整卷渲染检查实际结果集合、逐大题叶子题数和分值、槽位题型/顺序/模板绑定；不完整或失败槽位不登记整卷文件，REVIEW_REQUIRED保留教师复核提示，不冒充PASS。
- 生成文件 ID 按 job/audience/format 稳定生成；登记检查会话/job绑定。模板资产读取仍要求匹配UUID、READY、受限MIME与固定storage key，教师听力稿未混入学生产物。
- 本地文件重建有单独 retry_render 分支，使用已保存题目，不调用模型。失败处理比对未变化的 workflow baseline，防止吞掉本地渲染异常。

父代理提供的87项离线、14项前端/build和3项真实隔离测试库+fake模型全流程结果尚不能替代实际76题整卷和页面验收。本报告此阶段不签整卷PASS，也不签学科正确性。
