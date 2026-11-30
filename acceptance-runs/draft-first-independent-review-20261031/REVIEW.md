# DEV-25 独立审查：需要修复，暂不签收

日期：2026-10-31（Asia/Shanghai）。对照 docs/plans/2026-10-30-draft-first-paper-editor-handoff.md 与实施方 SUMMARY.md/report.md。
本轮只读审查业务代码、重跑离线测试与新增独立复现脚本；未改业务代码、未做DDL、未调用计费模型、未重发95d6旧任务。

## 结论

已有新模式、版本化存储、角色和界面代码，不能说没有实现。但“P0–P4完成”不等于功能闭环：以下5项可复现缺陷需要修复。现有32项离线测试通过仍未覆盖这些问题。

当前127.0.0.1:8000的openapi不含draft-mode/draft-jobs；当前配置业务库to_regclass('draft_first_sessions')为空。说明本地当前页面未接上新模式，不能直接通知用户刷新即用。迁移/服务更新应依授权进行；本轮没有代做。隔离数据库3项和真实模型调用结论来自实施方报告，本轮未重跑，不作独立背书。

## F1 / P1：页面地区格式与后端不同，生成入口被阻断

位置：apps/web/src/pages/conversation/DraftGuidanceCard.tsx:27；ConversationRegionField.tsx:38；services/draft_first/input.py:22；services/api/routes/workbench_draft_routes.py:67。

页面地区字段是省市拼接字符串，如“陕西省宝鸡市”，apiDraftPaper原样发送，路由直接prepare_draft_input。后端validate_region要求含province_code/city_code/data_version的对象。

复现：将页面实际类型值传入_values，立即报“请先选择省份和城市”。不是教材、模型或迁移问题，即使部署也会发生。

修复要求：统一浏览器、请求schema、后端地区合同；使用现有可信目录解析/校验，不能关闭地区校验。验收必须通过真实下拉选择→真实POST /draft-jobs准入（模型替身的隔离环境亦可先测），不仅测组件字段存在。

## F2 / P1：同一操作网络失败后重试换operation_id，存在重复调用风险

位置：apps/web/src/pages/conversation/useDraftPaper.ts:30、52、56。

operate先生成operationId A；run又把pending.key设为B；action忽略run传入的key而发送A。若服务端已受理但响应丢失，下一次相同操作改发B。后端按operation_id作为幂等键，无法识别同次重放。服务端会话版本可能进一步拒绝，但不能依靠偶然版本冲突实现幂等。

独立hook替身测试连续发送相同ASK并模拟response lost，两次ID不同，证据retry-reproduction.json。没有实际调用模型。

修复要求：只有一个稳定的operation_id/幂等键来源，在构造请求前冻结，传给run与API同一个值；失败保留，成功才清除。增加“服务端已提交但响应丢失”、双击、刷新恢复策略回归，证明只创建一个任务/操作记录；不能自动重发未知run。

## F3 / P1：答题卡跳过子题，无法与试卷一一对应

位置：services/draft_first/render_student.py:49-59。

遇到subquestion直接continue；整道复合题仅给一组区域。复合题有两道子题时，生成答题卡没有1(1)/1(2)标识；子题有选项时还会汇总到同一选项区。

复现：合法PaperContent含q1及两个subquestion，实际生成DOCX后读取段落，子题编号全部不存在（reproduction.json）。

修复要求：以真实可作答节点建立answer-slot manifest，区分题组/父题与实际子题，保留每个子题编号、选项、作答区、对应分值。覆盖复合题混合题型、子题含图、只读学生卷/答题卡对应，不能仅检查“大题号存在”。

## F4 / P1：独立评分已保存，最终学生Word仍不显示该分数

位置：services/draft_first/render_student.py:12-26；docx_helpers.py:31-39。

score_labels会给独立评分owner生成标签，但_render_node仅在question/subquestion分支使用labels。独立评分绑定paragraph或section时，最终Word只写文字、不写分数；答题卡独立栏也只写内部owner ID，没有分数。

复现：公开paragraph“书写评价”绑定KNOWN独立200分值单位（即2分），confirmed=True实际导出的DOCX有“书写评价”但没有“2分”。这是渲染缺陷，与旧求和清零缺陷不同，不能用“后台合计100”作为已经解决的证据。

修复要求：公开展示独立评分项目名称/说明/分值；汇总关系防重计，不能把内部ID打印给客户；初稿与已确认版本行为分别测试。覆盖不限于书写的独立评分项，不按标题写特例。

## F5 / P2：manifest中Word书签与实际导出的书签不一致

位置：services/draft_first/repository_read.py:84；docx_helpers.py:14-15。

manifest对q1返回draft_q1；渲染使用SHA1后返回draft_e0417928efb829deba05。实际DOCX书签里没有manifest声明的名字，后续按manifest定位Word元素会失败。当前HTML通过data-node-id点选不受此差异直接影响，但不能据此声称Word映射已通。

修复要求：预览manifest与DOCX调用同一个书签生成函数；导出后逐项核对存在/唯一性和revision一致。PDF page=null是报告已承认的另一未完成项，不可混称本项已经解决。

## 其他未验收项（不冒充已复现缺陷）

- 完整真实浏览器四阶段、客户确认后修改失效、实际Word/PDF逐页可读性未做。
- 真实材料图片替换/资产来源、共享材料依赖、跨书范围完整性仍需专项验证。
- 新draft worker直接draft_author整卷调用；原方案要求的独立内容理解/复核和逐题增量可恢复链路，需实施方逐条说明差异和证据。一次模型小卷直调用成功不证明生产路径完整。
- 独立评分旧修复使用“空题+正分+整卷闭合”识别，应补原文评分语义证据与歧义处理，避免又把新的程序启发式当通用规则。

## 可复现命令与证据

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL= .venv/bin/python -m unittest tests.test_draft_content tests.test_draft_scoring tests.test_independent_scoring_legacy tests.test_draft_worker tests.test_draft_render
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL= PYTHONPATH=. .venv/bin/python acceptance-runs/draft-first-independent-review-20261031/reproduce.py
node acceptance-runs/draft-first-independent-review-20261031/retry-probe.mjs
```

第一条32项通过，见offline.log。第二条复现F1/F3/F4/F5（无模型/无DB写入），见reproduction.json。第三条复现F2（hook替身，不是真实网络模型），见retry-reproduction.json。

## 接手修复顺序与再次交付

先修F1/F2→补复合题答题卡及独立分展示F3/F4→统一书签F5→跑新增回归与旧32项→在获准环境部署迁移/服务→真实浏览器与文件验收。

提交每条问题的修前/修后证据、新的HANDOFF、运行环境与实际尺寸；不能只重跑原32项。保持旧PAUSED/UNKNOWN任务与资料，未经指令不重跑95d6任务。代码与离线修复完成仍需区分“部署完成”和“客户/原助手独立验收完成”。
