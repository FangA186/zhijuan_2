# DEV-08 后端 checkpoint：全卷 compact map 与边界修复

日期：2026-10-09。该报告只记本任务代码、确定性测试和只读失败诊断，不替代root的新真实解析验收。

## 改动

- Parser每次从whole source bundle构造一份有界compact输入：短source alias、`kind`、原文text和可选OOXML table cell locator `[table_id,row,column]`。visual fallback段不交模型；图片OCR仅作语义输入提示，不hydrate成正文。
- Root按最新健康OOXML bundle复算144个语义段、11个eligible表格cell段；compact source input含table locator后为13,749字符，低于16,000硬限，超过上限则准入前失败。原文text约5,829字符。
- AI只返回全局section/material/question/option树、顺序及source alias分组，答案只返回私有answer source映射；不返回正文、答案或unclassified原文。受信service从原bundle精确hydrate full TemplateDocument v2、私人答案、anchors、assets和source handling，校验每个源段只出现一次。
- Worker遇到`complete=false`、bundle errors、超16,000字符、或过滤visual fallback后无语义输入时，在首次模型调用前失败；不截断、不改预算或自动扩调用。当前健康样本预计划1次调用，max_calls=32、native单次180s、预处理300s、收尾60s。预算proxy仅对唯一system Role=template_parser使用受信32768输出cap与thinking high；其他角色仍4096/原thinking配置，reasoning不转发、不捕获。
- hydration后调用受信`coalesce_tables`重建可安全重组的普通矩形表格，再由visual review helper把整页图像内容留在teacher-only unclassified并阻断确认。
- 教师改source handling时，以可信bundle按当前draft重建private unclassified/answer，和draft CAS同事务保存。document归类移除私有副本，answer归类仅进teacher answers端点，撤销时从可信source恢复private状态；无指定题目时使用`reference:<source_id>`答案附录标识。
- 流式代理先缓存完整content/arguments并验证最终JSON对象，成功时才发单个content chunk。完成但JSON无效时不转发正文、不重试，账本记录INVALID_OUTPUT及已知usage/finish_reason；传输中断仍保持UNKNOWN。

## 失败证据

第二次真实失败job `cc4399d2-f252-4995-af5e-0c8deb1ae6dd` 对应native run已完成且`partial=false`；output为2213字符，JSONDecodeError L1 C2213/position2212，usage为3267 input、948 output、4215 total。预算reservation HTTP 200/SUCCEEDED且token usage相符，但`finish_reason/content_json_valid`未记录。只读结构探针确认删去最后一个`}`后余下内容可解析为JSON对象，存在一个多余闭合符号；没有证据将其归因于token上限截断或stream拼接。原run保留且未重试。完整安全metadata见[BUG-20261009-018-failure-before.md](BUG-20261009-018-failure-before.md)。

修前修后Bug流程记录：BUG-20261009-018（流式最终JSON核验）、BUG-20261009-021（草稿/私有迁移）、BUG-20261009-022（跨chunk结构缺口）、BUG-20261009-027（来源预处理准入）。各搜索回执在同目录`bug-search-*.json`。

## 后续真实run只读检查

- 第四次主卷run在16384输出帽下strict schema只拒绝两个`question_kind="mixed"` enum值；schema未放宽。Skill明确支持枚举、未知值null和教师核对、材料组父子边界。
- 第五次主卷run的schema通过但语义质量不够：144 aliases覆盖143/144、无重复，缺`s084`；结构输出1 section/12 questions/10 options/2 materials/70 unclassified。该结果未采用，未将预期题数/结构注入生产提示。
- 第六次主卷run在parser-only thinking high、32768 token配置下正确覆盖144 aliases且无重复，但strict tree验证拒绝了section父节点为section的7个节点；schema未放宽、结果未采用。Root/Astra请求只改Skill约束parent矩阵，Skill现明确section.parent=null/material.parent=section/question.parent=section|material_group question/option.parent=question，且不新增activity/article wrapper。
- Root已暂停新调用等待Astra独立建议；下一次真实run结果需单独归档。本报告不将结构未验收结果记为PASS。
- 目前source helper的16,000字符阈值是临时保守值，不是模型上下文限制。设计上应依据严格schema转换后的UTF8 provider request body总量，以预算proxy的200,000字节前置门为最终可计费边界；剩余差额必须覆盖schema/system prompt/tool schema和32768输出预算。可给parser提供单次全局map更大的安全source字节窗口，超proxy门在reserve前明确拒绝。输入≤200KB UTF8（包含schema/prompt）+32768输出token与官方1,048,576 context相比有充足余量；当前本地没有DeepSeek tokenizer，不能把source字符数伪称tokens。
- 一个离线结构估算fixture（200 question nodes+800 option nodes）在当前同构node schema序列化约187,126 bytes，说明输出32768 tokens对极端200题/每题4选项组合可能有压力，需由root批准的无答案synthetic长卷单次真实解析验证；若超限，优先按节点kind精简输出shape或另行批准output cap/timeout，不做静默分段和自动重发。该估算不是模型tokens实测。
- 可执行的最小输入边界建议：compact source JSON `<=80,000` UTF8 bytes。将JSON字符串双层编码按至多约2倍转义预留，再留≥30KB给system instructions/schema/tool/provider包络，得到provider request body低于预算proxy的200,000字节硬门；该proxy门在reserve/upstream之前拒绝。当前健康源compact payload约22KB UTF8，支持余量约3.5倍；超过80KB提示拆卷而不静默分段。此值须root确认与部署中的proxy preflight一致后才能替换当前16k chars配置。
- BUG030的持久reconciliation实现从source bundle与job.run_id重建validation request，只对既有Hermes run执行GET；UNKNOWN仍保持RECONCILING。单次运行限制5秒，采用退避与总reconciliation deadline，另有显式POST recheck入口，不创建新队列或自动POST解析。

## 验证

- 本地后端/解析/source boundary/私有迁移/table/stream/cap/role-routing/reconciliation定向：118项PASS；没有发起模型调用。
- 专用PostgreSQL `zhijuan_template_editor_20261009_test` 的API/Worker/GET-only recovery FakeParser集成9项PASS：CAS、异步任务/取消/late proposal、资产读取、16k输入前置拒绝、source private migration的document→undo→answer迁移、worker restart恢复、unknown/failure/cancel late状态及legacy/changed source revision；每条连接断言current_database。
- OOXML表格/锚点/image asset定向回归PASS；完整错误source bundle在解析调用前失败。
- `.venv/bin/python tools/check_code_lines.py`：0个维护文件超200行；`git diff --check`通过。

## 2026-10-09 后续冻结候选

Root复核旧16,000字符阈值为应用自设边界，批准统一改为compact JSON最多80,000 UTF-8字节，输入序列化按所有来源合计；Unicode和JSON转义后的字节数都计入。它是应用单次完整全卷请求限制，不代表模型上下文上限。超过限制时保留上传原件并提示“原文过长，暂不能完整解析；原件已保留，请换一份较短的完整参考卷。”不拆分、不丢页、不截断。代理继续对schema/tool注入后的完整provider body执行200,000字节硬门，拒绝发生在任何预算reservation之前。

Root批准parser专用`deepseek-v4-pro`、thinking high、受信输出帽65,536 token、单次调用360秒；proxy仅在可信唯一system `Role: template_parser.`下接受pro模型并保留原model字段，其他role仍只能用flash且输出帽4,096/原thinking。Hermes parser模型由`ZHIJUAN_TEMPLATE_PARSER_MODEL_ID`单独配置，部署配置例子已更新。没有发起新模型调用。

Skill还明确了短标题/题号/分值/时长是必要短metadata，长原文不重复输出；显式子题编号及边界必须保留为children，即使分值未知也置null，不能压成solution叶；当一个段落包含共享题干和多个children时，source alias只挂父节点一次，不复制到children。schema层级保持严格。

新回归覆盖超过旧16K字符阈值但小于80KB的长中文正例、Unicode、JSON quote转义及多段合计超80KB拒绝；proxy测试构造原始请求低于200KB但严格schema注入后超过200KB，确认在reservation前拒绝。另补validator负例，缺失的非空parent id必须返回受控结构错误，不能放行到hydrate后成为KeyError。

当前后端定向组：100项PASS（input limit/Skill contract/document boundary/proxy/stream cap/reconciliation/Run-Ref receipt），200行门禁、`git diff --check`、`bug_memory check`通过。BUG-022仍OPEN，因为真实compact map语义结构质量尚未通过。Root记录第八次仍以32768输出帽触发HERMES_OUTPUT_TRUNCATED，usage在Hermes job中缺失；旧run保留，不据此声称新配置已真实验证。

## 当前未验收项

- Root已开始新cap/thinking配置的新解析；本checkpoint生成时尚无结果，必须由root归档真实native状态/usage/结构验证。所有历史失败job不重试。
- 真实mapping质量仍未由FakeParser证明；第5次主卷mapping实际覆盖/结构质量不足，期待后续受信配置新run。
- `public_structure`到planning的混合材料组投影链由BUG-20261009-025另行修复，root/Luna正在接手；本后端报告不声明对应确认路径完成。
- BUG030恢复机制已接入现有scheduler和显式recheck endpoint；Fake PG验证通过，真实Hermes worker重启演练尚未做。
- Astra需在当前API部署后对BUG-20261009-021和private image fallback seed复验；本地浏览器实测不在该后端报告范围内。


## Run-Ref用量回执冻结候选

- `http_runner`仅为template_parser system instructions附加服务端生成的唯一`Run-Ref: <task_ref>`行；其他role无标记。proxy在prepare阶段先验证唯一可信marker，随后reservation后将同一reservation_id绑定到task_ref/role/model；缺失或歧义marker在reserve前拒绝，绑定失败记NOT_DISPATCHED。
- 增加受认证`GET /internal/receipts?task_ref=...`，通过精确task_ref读取单条只读receipt。runtime只在原生RunResult没有usage时查询，并要求receipt中的task_ref、role、model与原RunRequest完全匹配；不读取最近账本项或猜费用。parser invalid output单次失败落INVALID_OUTPUT用量receipt，不自动重试。
- proxy/receipt/runtime合成回归覆盖正确用量、invalid output已知usage、缺Run-Ref零reservation、pro仅parser、user角色标记不提升权限；本次组合定向100项PASS。这个结果尚未由root部署到真实native调用，下一次真实job需核对Run-Ref可从Hermes抵达proxy并将receipt回填到parse job。

## BUG-20261009-037：已取消客户端写断连后的provider终态

Astra真实取消job `27b5c33e-07ee-4eee-8203-165602618122` 的安全proxy日志显示 `stream_done=true`、`content_json_valid=true`、`finish_reason=tool_calls`、usage 3959/1349/5308，向已取消Hermes请求写content时发生 `BrokenPipeError`。只读sqlite当时显示reservation 877为UNKNOWN，job本身已为CANCELLED。修前metadata证据保存在 `BUG-20261009-037-before-safe.json`，旧reservation 877未修改。

`serve_stream`现只在provider `[DONE]`、strict JSON对象验证成功、finish_reason为正常终态时，将client写入BrokenPipe记为provider SUCCEEDED并保存usage。代理不改动Hermes job的CANCELLED状态，不调用重发，也不将缺失`[DONE]`/无效JSON/截断提升为成功。若provider已完整但客户端断连，本地合成回归验证账本保存终态usage；若客户端断开时provider尚未发`[DONE]`，仍记UNKNOWN。相关回归：`tests.test_template_stream_client_disconnect`、`tests.test_live_budget_stream_errors`。
