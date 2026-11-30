# DEV-08 独立验收矩阵（2026-10-09，持续更新）

本报告由独立 Astra 验收记录。API 8018、Web 3002、PostgreSQL `zhijuan_dev08_acceptance_20260930`、隔离 Chrome CDP 9341；角色为本地教师，不代表已验证生产多租户身份权限。付费调用由根代理协调；本代理仅执行两次明确授权的小 DOCX 浏览器上传，其余观察既有真实任务。未提交、发布或运行新卷命题。

**当前结论：主原卷经过明确教师纠错后，全文编辑、确认及安全投影链路通过；整项验收仍未完成。** 长卷真实 AI 遗漏全部题目与共享材料的关联，不能因为全文覆盖与题数正确便确认。旧取消请求的费用账本仍待审定。初始失败、AI 初稿及教师修正版本分别保留。

| ID | 范围 | 当前结论 | 当前证据及边界 |
| --- | --- | --- | --- |
| A01 | 正常上传异步入口 | PASS：真实小表格 | 实际 native file input 选 DOCX，一次 POST202，真实任务轮询到 COMPLETED 并自动打开画布；`browser-upload-admission.json`、`browser-upload-result.json`。未绕过浏览器设置；不是实体 OS 文件对话框测试。 |
| A02 | Hermes 角色、隔离、schema | PASS LIMITED | 独立 parser container/profile、仅 parser Skill、无 DB/外部工具权限；真实 ledger878/879 task_ref 与 requested/served Pro 一致。严格 schema 曾阻断错误结果，无误落 solver；`primary-pro-ledger-identity.json`。全部容器负例由根代理报告，不能只用 prompt 代替隔离。 |
| A03 | 无语义正则兜底 | PASS：已观测链路 | 多次真实 schema、JSON、覆盖失败均保留 FAILED，未生成伪成功结构或自动再收费；OOXML 是物理提取，compact hydration 不猜题型/分值。 |
| A04 | 指定四年级原卷 | AI 初稿 LIMITED；教师纠错后 PASS | Pro v3 为7大题、21顶层、24评分叶子。初稿错配一图、题17图序错误、父题组分值空；教师在正常 UI 移图、重排、补8/6分、逐项核对后 v27 确认200。`main-pro-v3-review.md`、`primary-image-order-correction.json`、`primary-confirmation.json`。不能宣称 AI 初稿全对。 |
| A05 | 全文和来源覆盖 | PASS LIMITED | 133 OOXML 段顺序逐段一致、11图像素一致；未知页码为null。主初稿157来源全覆盖、143落块内容核对无改漏。教师终稿120doc/30answer/7明确excluded、无交叉，`primary-final-privacy.json`。不保证 Word 完全相同排版。 |
| A06 | PDF/扫描/多图/公式/表格/长卷 | PARTIAL | 四格式 source 初 FAIL 后 visual fallback 保留物理页图，默认私有待核；非真实AI全格式端到端。普通2x2 DOCX真实AI→可编辑table→保存刷新已通过。长卷20833字符/80sources全文精确保留，但15题 material_ids 全空，当前 FAIL；`long-material-association-initial.json`。80k UTF8准入范围，未实现原计划分段归并，须记录方案变更。 |
| A07 | 分值、题数门禁 | PASS LIMITED | 未知分值不0；不一致阻断确认；主教师修正后24叶/10000分，7大题合计一致。长卷原初稿两大题分空且无unresolved仍保留证据，等待补分及关系修复后确认。 |
| A08 | 答案隔离 | PASS：本地教师/API/投影 | 主原27答案段全private，乱序题13答案绑定正确；答案标题与两张答案页教师归入private。公开投影无正文/答案/assets/source。答案须独立带draft_version接口。合成私有图片分类/撤销迁移通过。未声称生产用户身份矩阵或真实author/solver新命题通过。 |
| A09 | 草稿版本、冲突、晚到保存 | PASS：合成HTTP+浏览器 | 实际并发写、旧ETag409、本地保留、恢复重载；延迟真实PUT响应未覆盖后输入，二次保存正确；网络失败后本地保持。`synthetic-conflict-network.json`、`synthetic-late-save.json`。 |
| A10 | 取消、迟到解析、重启对账 | PARTIAL | 真RUNNING取消→RECONCILING→CANCELLED，native取消、单job/run、draft1不应用结果。旧877 provider实际5308tokens，ledger仍UNKNOWN，费用待审计。迟到proposal/adopt/重启恢复有开发者专库FakeRuntime集成；本代理未完成真实浏览器adopt。`real-cancel-native-db.json`、`cancel-877-fee-review.md`。 |
| A11 | 确认、版本留存、投影 | PASS LIMITED | 主v27与真实小table确认200，返回向导；主投影7节24叶100分。AI initial_parse_result与独立编辑前快照完全相等，终稿分开；双CAS恢复原默认selection，当前job与server spec完全未变/ETag17。`initial-snapshot-regression.json`、`primary-confirmation-audit-restoration.json`。确认后编辑使规划失效的真实浏览器路径未独立完成，未触发新卷命题。 |
| A12 | 纸面内容编辑 | PASS LIMITED | 主真原卷可编辑、图片跨题及同题移动保存/撤销/重做；真AI普通table单元格12→13保存刷新；合成math KaTeX即时预览。复杂原卷写字格以页图保留，不冒充可编辑表格。 |
| A13 | 结构增删移动拆并 | PASS LIMITED；关联入口待补 | 合成跨节、拆并、增删、小题/大题排序真实保存；BUG034顶层计数与局部children编号正确；BUG036删除独有source→excluded/ack，共享源及答案保留，undo完整恢复。原BUG024“每节点全局连续”通过语义已撤回。长卷材料关联缺失需教师入口。 |
| A14 | 输入、撤销、自动保存 | PASS LIMITED | CDP IME start/update trusted，组合期1.45秒+MetaS无PUT，commit后200；commit事件非实体OS输入法，因此不宣称实体输入法验收。多轮undo/redo/autosave、保存失败恢复均通过。 |
| A15 | 1440桌面 | PASS：已测路径 | 主与合成实际按钮、保存/确认、原件第8页定位、材料定位，最新pageerror0。原console历史current-job404仍属环境旧项；不把全部生产页面宣称无错。 |
| A16 | 390手机布局 | PASS：已测路径 | Portal单滚动容器、答案/原件可达，长答题线完整换行不裁题号；中文题型、独行大题标题。主原件定位面板y199、材料引用滚到正文。`r017-*`、`r035-answer-line-evidence.json`、`final-main-locator-regression.json`。 |
| A17 | 旧模板/失败恢复 | PARTIAL | 旧已确认模板读取保持，failed最新job刷新可恢复，不自动重发。正式旧生成全流程未触发。 |
| A18 | 记录、门禁、阶段签收 | NOT COMPLETE | 独立失败证据保留、各版本结果分开。开发者build/unit不冒业务PASS；根代理负责实现记录/Notion/finish，当前矩阵不代签整体。 |

## 主卷教师修正与恢复

原件 SHA256 `8168a43208b83085fd01c0a025d3801352c4cf4e357eb3788ba1f193eaec454b`，主模板 `db1498af-ec58-4119-aa3a-0ff997f400ef`。Pro初稿v3保持在私有初始快照，独立比较完全相等。教师将来源p89-i1从q10_3移到q11，修正q17三张图的视觉顺序，补父题组8/6分；图asset/block/source/anchor全部保留。

已实际打开并视觉核对13页原件。保留页1/9/10/11公共图像fallback以保存写字格/作答线/作文格；页12/13与答案标题归private；页2–8在既有原文/图片完整及图序校正后明确排除重复预览。不是批量跳过核对。

最终draft27、确认 `b7e5c065-2329-4b26-96e7-66b3611ebbed`、template/structure版本2。双条件CAS只恢复本次仍拥有的selection，原当前试卷job及server spec快照保持完全一致，spec ETag17。未把合成或主验收模板留作用户默认选择。

## 当前阻断与未测范围

1. 长卷AI题目与材料关联全缺；现画布无关联按钮，因此当前不确认长卷。原件→AI全文覆盖PASS仍成立，但阅读组语义FAIL。
2. 真实取消旧reservation877需受审定事件对账；不记零费用，也不把业务CANCELLED改成功。
3. 多格式完整真实AI、实体OS输入法、真实迟到proposal浏览器采用、确认后修改/旧规划失效浏览器路径、生产身份权限及新卷author/solver全流程没有独立业务PASS证据。
