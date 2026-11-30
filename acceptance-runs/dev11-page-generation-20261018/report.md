# DEV-11 真实页面生成验收（进行中）

2026-10-18，Astra主线程验收，gpt-6.1-sol子代理开发。当前不是APP-E2E PASS，也没有最终学生试卷交付。

## 范围

真实3002页面、8000 API、本机Worker/调度器、隔离Hermes与既有GPT中转。用户明确批准本次沿用现有通道。只生成学生卷；答案、解析、盲解和解答审核不生成，付费答案与支付实现后置。不重复桌面/390px布局专项。原件为用户原三年级语文Word，不用人工测试卷替代。

## 实际操作

1. 在内置实际浏览器打开3002，点击“新建试卷”，得到session `8787a839-1b63-5c51-a9c6-b13529634d5a`。
2. 点击添加参考卷，通过文件选择器选择原DOCX，填写只生成学生卷要求，点击发送。
3. 首次job `41fdc9dd-7d1a-4eca-b4b2-6489cdea5619` 在模型调用前失败，hermes_run_id为空，错误NATIVE_IMAGE_OCR_ANCHOR_AMBIGUOUS。保存截图01-parser-failed.png。附件误报可出卷已登记BUG-004，5整页visual_fallback误当内嵌图登记BUG-005。
4. 同Word真实source bundle离线复现、修复后_request可达，8内嵌图唯一映射。API/Worker在QUEUED/RUNNING为零后重载。刷新页面确认附件显示“结构提取失败”。
5. 同会话从文件选择器重新选择原Word并发送。新job `fe1be5c4-edb4-478a-86e3-42f18531392e`，template `60c9ea84-bedd-4efe-a624-5bf663b1bd56`，真实Hermes run `run_6d08db4c48ff4694a16586a2a7112ec5`，Hermes已completed、hermes_output_valid=true，实际total_tokens=42856；compile_proposal因7个table选择器缺少prompt块索引拒绝（NATIVE_SELECTOR_INVALID），最终FAILED。保留原结果和成本，不重放旧UNKNOWN，也未修改模型原输出来伪造通过。

## 运行恢复

起始doctor显示Worker/dispatcher心跳过期。普通start-generation曾READY，但中断后子进程退出；改为本地launchd托管两个长驻入口，复用原脚本加载环境和PID记录（无凭据写入plist），随后doctor各项READY。API由既有launchd服务重载；预算容器仅restart，保留原镜像、挂载、ledger。学生Skill由本机adapter以内联instructions传入Hermes，未替换镜像或伪造容器目录挂载。

启动前确认RabbitMQ generation队列ready/unacked均0，outbox待投递0，仅2个历史RECONCILING整卷任务。其身份与版本留old-reconciling-before.json，最终需回读比对。后台恢复不清库、不取消或重新派发这些任务。

## 现有证据与限制

- mode-publication-review.txt：本线程独立核对冻结学生模式、旧模式兼容与正式发布拒绝。
- 分模块离线证据见dev11-student-diagram-20261018、dev11-native-followup-20261018、dev-11-native-proposal-20261018、dev-11-attachment-status-20261018。
- 真实模型解析终态、实际规划/学生作者调用、文件生成、逐页视觉、页面刷新与最终角色/费用审计仍待完成。

6. 网页重复同名上传暴露附件按ID或名称提前匹配旧文件的缺陷，BUG-006修复为ID优先唯一匹配；实际页面复验两次上传下载URL各自绑定不同template/asset，证据截图02-real-parser-running.png（保存时模型已经终态失败，文件名仅表示采集步骤，不代表RUNNING结论）。
7. BUG-004追加修复无证据的“已完成分析/已核对要求”以及原件存在却提示待上传；页面已热更新看到“当前处理状态”，API已重载，完整失败提示待复验。BUG-007收紧模型端选择器合同中table block索引语法，当前仍待新真实解析验证。

8. 第三次网页上传（第二个实际模型调用）job `4f736e04-ae9a-412a-97f8-001a3e4acc44`，template `40340a29-0d68-4a99-a64e-9278784b8a6b`，run `run_78d347863fea40e294eec498ac7e372f`。Hermes completed，total_tokens=44423，但本地结构校验FAILED。读取已完成assistant结构，不读取模型思维。BUG-008修复同一材料组父/子重复覆盖被误判跨组的服务缺陷，原结构可通过；继续编译发现两个表格子题缺少题面selector，及两处学生图段误标blank。这些语义内容未由开发脚本改写，未保存READY。
9. 模型调用暂停期间开发显式一次结构修复入口；旧结构题型/分值等冻结，源/会话版本、幂等、当前task和已终态run准入，未知状态禁止；实际执行仍经隔离Hermes与旧预算。调用前先验证全部非修复范围门禁，避免只修一个错误后再次计费失败。当前尚未点击该入口。
10. 主线程直接读取原Word学生题干p35/36、p46/47及源page-1实际渲染图确认：第9题是句子与四组拼音田字格，第12题是思维导图，均学生题干而非私有答案。答卷重复题号在后续答案分节，必须按真实sectPr分节。原件图路径 uploads/templates/40340a29-0d68-4a99-a64e-9278784b8a6b/dc4a563e-ed87-423d-9a5a-ade7b1fd7973.png。本次允许模型修复已由源节/题号证据限定的混合图文段错误分类，保留源几何，真正其他blank区域冻结；不添加renderer绕过marker。

目前两个真实解析调用total_tokens合计87279，金额与用户答案付费定价未推断。没有执行学生作者、答案或盲解角色，也没有实际学生产物。

11. 实际网页点击“修复结构绑定”，新job a45e3b35-a529-49cd-97a7-9817e5498c85，parent_job4f736e04-ae9a-412a-97f8-001a3e4acc44，repair_attempt=1，run_546bb4de76d949a3a2f9efe59b4a0dd5。Hermes completed且结构schema有效，但结果仍漏p36四图及p47一图绑定，images均空，guard以“混合题干图关系必须精确覆盖”拒绝，FAILED。没有保存原生READY，没有最终学生文件。该次total_tokens=65591；三次真实解析/修复合计152870，金额不推断。
12. 原修复提示首句与图绑定例外矛盾已修为显式范围，并添加逐段必须图片关系/数量/类型列表（BUG012）；19项离线回归通过，尚未新增模型调用验证。每个原件一次修复限制保持，未为追求通过提高上限。
13. BUG011修复原生普通作答行数被通用6行默认/父max child覆盖的问题，46项离线含真实DOCX/PDF链通过；API/worker尚需下次正式出卷前加载这一完成于修复调用期间的修改。

## 本检查点结论

NOT_ACCEPTED：已实际网页操作并完成三次Hermes解析/修复调用，但结构绑定仍失败，学生作者/答案/盲解均未进入，最终学生卷不存在，90%格式与APP-E2E未通过。单次修复上限已用完，不自动新增调用。旧两条RECONCILING身份/版本不变，见old-reconciling-after.json；无活跃模型作业。

14. 用户随后明确授权当前原卷持续修复。新增操作员授权策略仅匹配template/session/source_revision；其他来源仍默认一次，UNKNOWN/活动任务/版本变化不可借授权重放。22项后端、4项前端回归通过。API/Worker/调度器加载了空间冻结、提示合同及该源授权；预算代理全局限制与历史费用未改。
15. 实际网页授权提示可见且按钮enabled；发现hook提交仍重复检查旧attempted条件，已统一调用与按钮相同的canRepairStructure谓词。刷新后实际点击成功：新job f095e993-4e1d-4102-8132-247972f7c639，repair_attempt=2，run_f912eed997814aa5a118e9d33b86e0f4，正在parsing。未绕过源/结构/图片/atom校验，也未直接写模型产物到会话。
