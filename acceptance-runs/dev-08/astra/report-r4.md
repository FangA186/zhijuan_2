# DEV-08 Astra 独立验收检查点（四）

执行者 GPT-6-Astra；2026-10-01。此检查点继续同一任务，保留全部早期报告和失败证据。**application_verified=false，完整流程尚未通过。**

真实页面范围确认已通过：修改作文自动清除 scope_confirmed；恢复原文后仍须教师重新确认；第二步“下一步”和第四步规划按钮均禁用并显示原因；实际勾选后恢复可用。覆盖桌面和 390px，未以 API 预置 true 代替。摘要不再把语言学科空 topics 误报为缺章节。证据 `chrome-language-scope-gate-r2.json`；修前第四步按钮仍可点击的失败保留在 `chrome-language-scope-plan-gate-initial.json`。

第三轮真实规划 job `820f35a9-2e72-48eb-979f-9533f942700f` 收到 native completed、合法 JSON 和真实 usage，但模型将顶层生成单元与子题计数、百分比与数量配额混淆，并把单一允许作品及来源 unknown 当成阻断冲突。后端如实 FAILED，未过滤冲突。预算 829：4125 输入、874 输出、4999 合计，DeepSeek flash；见 `chinese-planning-round3-provenance.json`。

第四轮真实规划 job `50ac8a4b-dc57-4012-a88d-db047120dddb` 在明确 counting_policy 后 COMPLETED，4431 输入、485 输出、4916 合计。独立核对三个顶层单元、五个叶子题，两个材料组同属真实古诗文大题；1/2/1/2 分和作文10分、手选《赤壁赋》、教师作文要求均保留，且规划没有自动确认。见 `chinese-planning-round4-verified.json`。规划 rationale 仍将 100/200/1000 的整数单位说成实际分值，该质量错误没有改写或冒充正确，修复待新轮输出验证。

随后在实际页面核对蓝图并点击确认，启动 generation job `5e68b7e3-79d7-40b8-8fe7-cf03598e6ef2`。结果为 PARTIAL_FAILED：第一组材料和作文 REVIEW_REQUIRED；第二组材料在两轮有限修订后因 `HERMES_OUTPUT_INVALID:REPAIR_EXHAUSTED` 失败。真实 author/solver/reviewer 均执行，但不能把它们执行成功等同完整出卷成功。见 `ui-live-generation-admission.json`、`chinese-generation-01-failure-metadata.json`。

独立只读对账了该 job 的全部 14 个 native run，均终态且有用量，总计 112959 tokens。历史服务端漏存其中一个 schema-invalid run 的完成用量事件，因此旧 job UI 的 PARTIAL_UNKNOWN 原样保留。`chinese-generation-01-independent-native-usage.json` 是独立总量证据，不是对旧 job 的补写；没有重放模型或读取隐藏推理。

实际输出内容不达标：q01 明确声明“原创生成·仿古赋体情境，非名家作品，亦非真实引文”，未使用教师指定篇目，业务判 FAIL。q05 保留记叙文、困难成长、责任坚持，但把“约600字”改成“不少于600字”，判 REVIEW。实际公共树没有答案私有键，材料与子题 ID、分值绑定正确。详见 `chinese-generation-01-partial-content-review.json`。这两个问题不能被结构 PASS 或绑定 PASS 覆盖。

生产输入修正已离线独立核对八项 PASS：古诗文必须真实原文、现代文仍原创；作者骨架不再把两者混为一谈；reviewer 收到独立 candidate_schema 与自身 output_schema；非法 solution_note 仍拒绝；三角色明确百分分；作文限定词不得改义。证据 `generation-input-contract-astra-r2.json`。尚须新轮真实模型验证，原失败候选不改写。

| 页面与公共边界 | 当前独立结果 |
| --- | --- |
| 生成结果异步恢复 | 修前页面持续显示排队、0/0、空卷，与 API 两候选不符；修后正常 reload 恢复三叶子、真实大题、持续部分失败警示，侧边栏不再生成中。`chrome-generation-rehydrate-r2.json` PASS。 |
| 终态进度 | 真实页面恢复 3/3、1失败2待复核、停止自动重连，能进入已有题目；`chrome-partial-progress-restored-r2.png`。100%仅为处理完毕，红色失败提示仍在。 |
| 教师材料子题答案 | FAIL：三处参考答案为空；两个子题复用同一评分块。真实契约 local_question_id/accepted_answers/solution 与旧 UI target_local_id/answer_text/explanation 不一致。`chrome-teacher-answer-binding-initial.json`。实现方正在修复；不能称教师结果页完成。 |
| 导出弹窗与失败门禁 | 修前双弹窗且部分失败仍可打印。修后桌面入口、390px单弹窗、PDF/打印/复制/JSON下载全禁用，原因可见；Word明确未开放。`chrome-partial-export-gate-r2.json` PASS。没有强制打印、下载或发布。 |
| 学生草稿预览 | 三个实际叶子按古诗文/写作大题显示，无参考答案标签；保留部分失败警示。这里只证明当前部分结果的学生草稿显示，不证明完整成卷或正式产物。 |
| 公共进度 API | 实际 GET 无 private/answers/rubric/solution/checkpoint/reasoning 等字段。`public-progress-surface-check.json` PASS。 |
| 正式学生试卷 API 与发布导出 | 实际 OpenAPI 没有 student 试卷端点；本任务不发布，不新增伪端点。正式发布快照 PDF/DOCX 未验；本地草稿渲染不能替代正式产物验收。 |

两次生成中 reload 的 CDP 事件游标被截断，`chrome-generation-refresh*.json` 如实保留 truncated=true；不依据其零 POST 记录宣称完整网络窗口通过。生成 job ID 未变化，未由验收者额外发起模型；刷新行为需在后续完整窗口或服务端 admission 对账补证。

后续必须完成：修复后的真实中文全链；第二个材料组/完整五叶子实际结果；教师答案/检查状态/实际分值显示；完整结果编辑、版本失效、桌面与窄屏学生草稿渲染/本地打印；现代文原创实际生成；英语实际保存与小场景；真实地区完整候选获得和确认；答案专册拒绝回归；最终稳定源码与范围报告。现有检查点不是最终签收。
