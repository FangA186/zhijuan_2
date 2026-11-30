# DEV-08 独立最终验收报告

执行者：`gpt-6-astra`，reasoning `high`，独立验收角色。日期：2026-10-05（Asia/Shanghai）。**完整方案 status=FAIL，application_verified=false。** 修复后的局部行为通过，不代表原方案“地区真卷 → 教师确认 → 受约束原创试卷”已完成。

## 环境与操作边界

- 代码：当前工作树，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`；存在大量用户与实现代理未提交修改。Astra未修改产品源码、未提交或推送。
- API：`http://127.0.0.1:8018`；Web：`http://127.0.0.1:3002`；实际PG：`zhijuan_dev08_acceptance_20260930`，007迁移由root部署。DB读取先断言current_database并设READ ONLY。
- 浏览器：Chrome154 headless，独立临时profile，CDP9338，命名session `dev08-astra-20261005`。桌面1440×1000、窄屏390×844。Chrome extension普通桥接超时后按root明确安排采用新测试profile；未修改安全设置、未复用私人profile、未重试旧拒绝blob或file chooser。
- 角色范围：本地教师工作台、界面的命题/审核视角、教师页中的学生预览。**未验证正式认证、角色权限或真实学生API。**
- 未物理打印、未保存PDF、未签署审批、未发布。学生打印测试只抑制最终iframe.print调用，实际运行产品的打印文档创建、公开投影及样式/字体加载。
- 初次3002错误指向常用8000时，244条全部GET，未进行任何写操作；发现后立即退出并由root重启正确路由。之后网络核验无8000请求。此错误阶段不计验收通过。

## 实际结果矩阵

| ID | 范围 | 状态 | 本轮证据与实测结果 |
|---|---|---|---|
| A01 | 当前job绑定版本编辑 | PASS | 缺If-Match428、非法422、另一结果token412、跨job同名q01旧token412、冻结子题分值修改422；合法材料/子题/答案解析/评分描述保存200。actual-edit-api.json、cross-job-token-rejected.json。 |
| A02 | PG追加历史与检查失效 | PASS | 旧中文q01 revision3、q03 revision2，generated/teacher_edit历史保留；新question_revision_id、content_hash、evidence_hash更新，无旧blind/reviewer。pg-edit-history.json。 |
| A03 | 保存后的真实重新盲解 | NOT_RUN / 未实现 | 只重新运行既有确定性校验；BLIND_COMPARISON保持REVIEW。MIN-08完整链路不能签PASS。 |
| A04 | 保存错误与多题脏状态 | PASS | 实际412后可见原因、保存按钮恢复、本地输入保留；q1未保存时保存q3，q1仍检查未知/失效；q3改动导航和刷新后存在。editor-stale-save-completed.json、editor-stale-save-mobile-completed.json、editor-multi-dirty-mobile.json、paper-after-save-mobile.json。 |
| A05 | 学生公开投影与打印隔离 | PASS（限定） | 教师背景5个评分区，学生导出独立iframe只有1打印root、0答案评分区、0完整私有solution、0宿主导航、字体loaded。不是正式PDF验收。student-print-probe.json、student-export-desktop.png、student-export-mobile.png。 |
| A06 | 编辑器学生预览 | PASS（限定） | 桌面/390px无私有Evidence tabs、评分DOM或编辑输入，完整私有解析不出现；这仍是教师页预览。editor-student-desktop.json、student-preview-final-desktop.json、student-preview-final-mobile.png。 |
| A07 | 盲解证据字段与null显示 | PASS（限定） | 原先真实崩溃和空步骤均保留；修后canonical四条text准确显示、同模型提示、默认0耗时显示未报告。实际保存后null明确未重新盲解、无旧步骤，不崩溃。bug005-final-verdict.json。最终patch后的材料组canonical分支未实测。 |
| A08 | 新模板上传与HTTP原件 | PASS（限定） | 新合成PNG经API上传201、原件GET200且字节hash一致，complete=true；浏览器新普通HTTP图像可见。未确认该新模板，既有选择不变；file chooser未验证。fresh-image-upload.json、fresh-http-preview-browser.json/png。 |
| A09 | 模板预览/刷新/版本失效 | PASS（限定） | 已上传现代文HTTP PNG1131×1600实载，桌面/390px展示目标上海、来源未知与确认状态；spec6→7旧plan失效、旧questions隐藏。modern-template-http-preview.json、modern-prepared.json。合成卷不计网络真卷。 |
| A10 | 现代文真实模型 | FAIL | 第一轮多输出父槽位（4252tokens），第二轮把“unknown但不构成阻断”写入非空conflicts（4327tokens）；服务端均正确拒绝，未生成现代文，无第三轮。modern-planning-failure-safe.json、modern-planning-round2.json。 |
| A11 | 英语真实生成与范围 | FAIL（链路完成） | 真实词表OCR206词、单槽/2分/school-library生成完成。但主考查答案careless与careful均不在冻结词表；不以同模型答案一致替代范围验收。english-independent-assessment.json、english-examined-vocabulary-membership.json。 |
| A12 | 真实终态用量 | PASS（tokens限定） | 英语6次native运行全部completed/nonpartial，native usage逐条等于持久化receipt，合计44274且job TOKENS_REPORTED；不推断货币费用。english-independent-native-usage.json。 |
| A13 | 地区完整真卷检索 | FAIL | 一次DeepSeek搜索92.49s后失败，search1/4、read0/10、candidate0/3，usage unknown；native取消已对账。无Firecrawl fallback、无自动重试、无完整地区真卷正例。regional-search-observed.json。 |
| A14 | 搜索刷新/选择隔离 | PASS | 实际刷新只读取同一job，搜索POST总数1；旧已确认英语模板未替换，390px明确显示失败和计数。search-network-final-raw.json、search-failed-mobile.png。 |
| A15 | 审核/正式产物真实性 | PASS（阻断与说明） | 旧record负例501；正式审批/发布禁用且说明未实现。固定hash、A4预检✓已删除，实际显示未验证。old-adjudication-rejected.json、review-unverified-fixed-mobile.json、reviewer-view-final-desktop.json。 |
| A16 | Review材料组分数修复 | NOT_RUN（修后浏览器） | 原页面q01/q03各3分却显示0已实际留证；递归分数修后仅Sol离线验证。随后切spec正常隐藏旧group，未把单选2分或SSR当作group3分实测。review-initial-findings.json。 |
| A17 | 007新增单词范围守卫 | PASS（守卫限定） | 初版went/go、did/do误FAIL已留证并修复；最终fresh-code对旧careless准确FAIL，worked/work、went/go、did/do、功能词和句子选项保留REVIEW。真实HTTP保存200后edit:3/checker15产生范围FAIL且manual_allowed=false；390px/桌面实际显示严重阻断，无准入按钮。未重新生成合格英语卷。english-guard-final-verdict.json、english-guard-browser-mobile.json/png、english-guard-browser-desktop.png。 |

## 真实模型与费用记录

| 场景 | Job | 结果 | 已报告tokens |
|---|---|---|---:|
| 现代文规划1 | a8a2b874-136f-4c94-9408-4be6d04d5244 | FAILED | 4252 |
| 现代文规划2 | 237f5b77-d0cb-41db-8322-f6b149822cb6 | FAILED | 4327 |
| 英语规划 | acd71bcc-25ae-4eb8-819c-c316f96830c7 | COMPLETED，计划仍待显式确认后生成 | 5056 |
| 英语生成 | f52baa76-7715-4998-9261-6faacd3378a9 | COMPLETED / REVIEW_REQUIRED，业务词汇范围FAIL | 44274 |
| 地区搜索 | e5e1f705-6cb2-4f5d-aaea-196cf2ed113f | FAILED，工具错误，native取消已对账 | unknown |

本轮上述已知tokens小计57909；不是完整用量或货币费用。历史未知账目没有被Astra改写。英语在后续编辑后旧盲解/复核证据清除，原生成结果及本轮原始FAIL报告保留。

## 不变量及仍未完成范围

Hermes调用链、独立author/solver运行、`score_x100`整数、共享材料版本绑定、学生公开投影、unknown费用不伪装known、本轮失败不放宽binder的边界保持。原r5及handoff004中的历史PASS/离线数字不冒充本轮实测，旧FAIL原件保留。最终显示回归窗口page errors0、console warning/error0，历史005崩溃另存。

完整地区真卷正例、现代文真实成卷、英语词表内合格新生成、编辑后真实重新盲解、三学段全量、正式认证/跨角色权限、正式学生API、审核发布PDF、DOCX与本地文件选择器仍未完成或未验证。不能据本报告将DEV-08标记DONE或APP-E2E整体PASS。

最终状态：英语spec8 / plan4已确认 / job f52baa76-7715-4998-9261-6faacd3378a9，q01为edit:3，可信检查overall FAIL，旧blind/reviewer为空，adjudications为空。已知tokens仍44274；没有重新调用模型或追溯重写旧运行。当前完整方案仍FAIL。

同目录final-report.json记录本轮相关源码SHA-256快照；哈希只标识受检源码，不替代运行、教学或产品验收。全量离线、Notion及任务收尾由root另行记录，本报告不冒认那些检查为Astra独立执行。

## Root收尾记录（非Astra重复执行）

已读取 `../quality-final-r2/report.json`：overall PASS，9个suite均PASS，application_executed=false、live_model_called=false。`../finish.json`为记录门禁PASS，但DEV-08仍IN_PROGRESS，明确不等于产品验收或阶段签收。运行就绪见`../runtime/final-ready.json`；主报告`../report.md`、影响说明`../change-impact.md`、新交接`progress/handoffs/DEV-08--review-20261005-005.yaml`。本报告相关产品源码hash在收到root最终收尾后再次核对一致。Notion同步由root另行完成和回读，本报告不提前声称成功。

清理：只关闭Astra自己的新CDP9338浏览器与临时profile进程；常用Chrome/API8000/Web3000未被修改或停止。
