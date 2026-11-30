# DEV-11 真实 v2 采纳与学生卷续接开发记录

2026-10-20，开发验证；最终视觉与教学验收按用户要求另开会话。DEV-11保持IN_PROGRESS。本报告迭代补充真实结果，不使用旧报告的55%或机械PASS推算90%。

## 授权、环境与边界

用户明确沿用Hermes+GPT中转、应用模型改gpt-6.1-sol、允许持续修复与GPT调用费用；只生成学生卷，不生成答案/解析/盲解。页面为127.0.0.1:3002教师视图，会话90d500d0-2e7a-54d9-b98a-9e1150918887。本地API/worker/scheduler、PostgreSQL、原生Hermes作者/解析器与预算代理实际运行。HEAD5dca92db，工作区保留大量原有未提交修改；未提交/推送/清理数据。用户免重跑桌面/390px整套，仍执行受影响网页操作。展示暂定三年级上册第一至四单元、100分、90分钟，不作为教材终审。

## 真实语义校正

旧f35任务及预算1025继续RECONCILING/UNKNOWN，费用未归零。新增显式授权新尝试入口后，真实c1任务完成但因未传冻结分界/尾部覆盖不足被拒；补齐frozen_manifest、134组件与128受信part清单。398e提案精确134roles但q19普通题使用material_title、七owner稀疏selector造成687extra，仍未采纳。服务从原持久拒绝提案及原生GET的完全相同输出构造受限角色/shape反馈；没有手改模型提案、没有读验收文件作为生产输入。

第三次cd57dde8/run_3ed32fd1cd7541f188c9a972f94e9661真实COMPLETED/65829tokens，经完整原compiler采纳为structure4/profile2，134组件、29编号、6学生图，xml-p141分界与原sourceSHA保持。v2-adopted.json保存准确指纹和关键材料/题干顺序。材料mg1的p42–43在q11前；mg2的p57–107在q16前，p109真正题干在位。教师图rId18/19排除。另修公开原子转context可逃闭包的守卫，不放宽原采纳规则。

结构更新使旧v1 renderfit/复核字段失效，实际GET确认不再投影旧报告；旧样卷保留且明确历史。相关分阶段报告列于证据索引，均不自动升级成产品验收。

## 页面规划和生成

教师页面确认完整原卷及展示要求后点击“确认要求并继续生成”，真实规划5173d216完成，规格/蓝图revision2。生成job052b2fa2-4030-4db8-9095-3f71a7313a81冻结structure4/profile2，student_only。两组阅读题经过各自正常有限修复通过，原第三题作者调用原生明确failed且无输出。最终先为PARTIAL_FAILED，11个public结果保留。

新增“重试失败题”页面/API，明确会新建调用、可能再计费、好题和旧费用保留。只允许当前原生学生卷终态PARTIAL_FAILED、无候选、可信GET确认原作者已失败且无partial/output；旧UNKNOWN和活动任务不得重发，已有候选须走版本化修订。会话/spec/plan/native冻结与事务CAS、If-Match/key、唯一outbox、防不确定POST重发均校验；旧通用resume不能绕过。

实际页面显示资格与费用提示后单击，新author:resume:1调用完成。原11个结果hash、蓝图hash完全不变，旧authorref及原未知费用保留。同job最终version308/COMPLETED，12个生成单元均REVIEW_REQUIRED，12个候选根只有public、16子题递归无私有答案字段并通过学生schema。tokens_used仍NULL，已知subtotal228654/PARTIAL_UNKNOWN；不得写为0或全量已知。generation-before-retry/admitted/completed.json为安全元数据证据。原失败报错“likely rate limited”仅Hermes时长启发式，未获得HTTP429证据，不把它写成确定限流根因。

## 当前渲染检查点

本地正常生产渲染首次失败：NATIVE_PAGE_COUNT_CHANGED，源学生基线3页，实际2页A3双栏，图6张、字/图出界0、文字保留等其它机械项未失败。系统未登记READY整卷。render-first-failure.json绑定structure4/profile2。render-failure/student.docx/pdf是同一生产renderer对真实持久候选的诊断副本，不是另起脚本编题或替代网页交付，不作为通过产物。

逐页查看实际2页与原3页：材料先后与原表格归属已体现；原第三页仅末尾判断表4行，生成文字短导致自然缩页。当前无hardbreak、141个段落及原pPr/A3/双栏保持，正文仍12pt；见render-failure/diagnosis.md及geometry-diagnosis.json。同时发现原空白作答线清空、题干与选项跨页，应独立窄修。不为了凑页增加空页/隐藏内容/缩字号，也不放宽检查换绿灯。

## 证据索引与验证范围

- dev11-semantic-explicit-retry-20261020：后端42/独立22定向；旧对账保留与显式新尝试。
- dev11-semantic-retry-ui-20261020：前端16与构建；不确定POST只GET。
- dev11-semantic-frozen-manifest-20261020：22定向；冻结输入覆盖。
- dev11-semantic-context-guard-20261020：31定向/独立6；公开闭包守卫。
- dev11-semantic-role-feedback-20261020：33定向与真实来源GET；受限反馈。
- dev11-structure-evidence-invalidation-20261020：23定向与实际GET；旧检查失效。
- dev11-failed-generation-retry-20261020：最终收窄38定向PASS；不覆盖已有候选。
- dev11-failed-generation-retry-ui-20261020：17定向与build PASS；本报告另记录真实click。
- dev11-v2-student-safety-20261020：最终12候选/16children的只读public/schema/冻结/旧费用核对；不代内容正确性或视觉验收。

上述目录均在acceptance-runs/。浏览器最终预览/Word与PDF下载/刷新、修正后真实导出逐页核对、Bug/Notion/任务记账收尾仍待本记录后续追加。未执行答案/盲解/发布/教师审批；正式90%视觉验收留给另开会话。


## 最终本轮开发与实际网页结果

源文字占高层按明确exact行网格、真实URN定位、单phase重叠union无缺行、glyph边界、样式继承、当前/承接段零段距与镜像页边距解释进行单次补高；真实probe与原PDF像素/字/图不变，源/候选/公开atom未改。12项包括真实隔离转换器锚点推进测试通过，根27项相关集成通过，独立12项窄审通过，DEV037保留原机械门禁。首次sourceframe三页产物仍发现图题/表头分页问题，未据机械PASS就结束。

继续修复了第12题题干与独立图的同leaf有限连接，以及源语义纯header首行重复/与首data连接；混合header+判断行不重复。小计划表仅当唯一sourceowner/同公开leaf且总行≤4时，与最多4个短题干/标题有界连排；受信blank作答cell只在布局识别中忽略，源圈号/旧答案仍由原blank处理清空。70项定向与独立19项专项通过；before/intermediate/最终产物分别保留于render-v2、render-v2-pagination、render-v2-final。最终逐页开发QA确认：材料在所属题前、q13子题选项连排、q12图题同页、table0标题/完整表头和数据同栏、q19标题题干与整张计划表同页、table2判断不重复、作答线在位。无缩字、删公开atom或页数门禁放宽。

随后重载当前本地API/worker/scheduler（确认无活动作业/待发outbox/RESERVED），真实网页输入“重新生成本地文件”并发送。命令理解经Hermes run_88a6de6efc8749f9aff0ea99e059940d，作advance_workflow/retry_render；指令理解本身有一次模型调用，不能说本轮零费用。已完成题面及蓝图没有重新生成，后续文件构建只用本地生产renderer，不生成答案。

会话v52、同生成job052最终workflow completed；当前Word/PDF学生草稿已登记。当前teacher实际页面分别点击PDF/Word预览，PDF.js各显示3页；从预览下载原文件，下载件复制到deliverables/hermes-student-v2-20261020/。分别GET后端文件HTTP200，下载件SHA完全等于后端与render_fit_report。Word正文XML和最终开发QA一致，实际下载PDF三页像素与逐页已核对的最终QA全部0差，DOCX媒体6个且不含实际测量URN前缀。刷新后v52/完成/当前草稿标签保持；测试时间内浏览器error/warn为0。详见final-delivery-audit.json、browser-results.json、browser-console.json和final-export/pixel-comparison.json。

当前PDF：35416f3d-cdb3-5274-810d-e440170188ec，349497bytes，SHA9913cdf7438ee1ca8e240cb439bea90d5fdfca187682463782f500450e572546。
当前Word：3ead8c16-ac05-5eb7-9df8-de331cedb554，50782bytes，SHA024fda3f45fd2a7bef6155a7ddb2edc30c926db3c1e944bb28a5f2cd8fc4885c。

实际浏览器还修正两项反馈：完成后NativeLayoutStatus不再提示重新出卷，仅在completed+可信当前草稿时提示可预览下载；预览窄视口隐藏下载文字后缺accessible name，加明确aria-label，真实Word/PDF下载成功。新前端构建通过。当前截图视口498×764像素；按用户要求未重跑桌面/390px专项，不声称完整响应布局或正式角色权限验收。

## 保留未完成项与过期证据

此处是当前teacher学生草稿链路的开发验证，不签APP-E2E或90%格式验收。report为REVIEW/accepted=false，26小问均需教师复核，答案/盲解NOT_RUN、未审批发布。BUG002继续OPEN：第9题原始public的相邻语境需内容复核；原模型定义、登记资产、PNG、selector和Word嵌图顺序完全一致，不能靠本地交换图冒充修复（dev11-q9-diagram-binding-20261020）。正式视觉与教学验收按用户要求另开会话；其他模板/学段/窄屏专项/正式权限/WPS渲染/历史导航未在本轮重测。

旧v1样卷及其机械PASS不代表当前v2；前序报告的“v2未采纳/尚无新卷/渲染失败/未浏览器验证”是当时检查点，已由本节对应事实更新但原证据保留。f35/1025等旧UNKNOWN及slot003旧失败未知费不抹除，整生成job tokens_used仍NULL、known228654/PARTIAL_UNKNOWN。正式费用以渠道账单核对，不由这里补零。
