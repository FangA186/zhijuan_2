# DEV-11 owner角色合同与受限生产拒绝提案修复

2026-10-20，关联BUG-20261020-002，已执行本轮Bug检索。仅开发、离线测试及只读生产来源核验；无模型调用、数据库写入、服务操作或提交。根任务维护Bug/Notion/影响与handoff。

## 结果与依据

真实398e任务的未采纳提案把q19/prompt/2（xml-p124）标为material_title，违反共享材料owner边界；同时错误公共table路径产生687个额外原子，七owner存在稀疏shape。因此新合同同时处理受信发现的role和shape问题，不能只改一个role后再次计费碰同一阻塞。

新增native_semantic_roles.py纯函数：compiler和模型输入共用按source owner区分的text_roles/image_roles；共享mg允许材料语义，普通题owner不允许material_title/passage/reading_instruction，图只允许diagram。输入仍有frozen_manifest精确两字段与134原子/逐源part覆盖提示；未放宽原采纳规则。

## 来源与修复边界

新job准入事务中，只查看当前session.task指向的FAILED semantic job持久semantic_proposal；要求相同template/session/source revision/freeze/原structure/native。2秒GET原Hermes run，确认单run、completed且非partial/非interrupted、同model，正常decode结果必须与持久原proposal精确相等。只冻结原提案，不从acceptance文件或人工诊断副本取输入；诊断无正文/答案/私有推理。

反馈hash绑定原job/run/model、session及版本、source revision、结构/native/freeze指纹与原proposal和bounded诊断。runtime与采纳时再次核对hash/context/model。当前精确受支持role/shape候选若GET等来源核验失败，准入拒绝，不静默退回自由模型调用；source已变、缺roles等不属于该受限候选的旧失败不被此规则误拦。

输出diff先于完整compiler：七个受影响owner仅允许在相同源paragraph/part/atom位置改同owner标量prompt/N，索引短且规范（0..99）并必须按源码顺序精确连续0..N-1，文本和图片统一编号；不得再用/header/cell路径。原Word物理table及table语义/坐标保留。其它owner路径、action、context、段落及part原子数、rId和图形shape全固定；资产语义只随同一selector双射迁移。roles/label_owner随原atom迁移；仅受信诊断列出的违规源part可从合法roles重选。所有新输出仍通过原schema、源hash/分界、scope/context、角色/编号/材料顺序、shape闭包及投影等全套compiler，不采用服务手工改写后的提案。

## 证据

- production-feedback-audit.json：本轮只读实际生产来源核验成功；原job398e/run_1e96073e52154010bf2bc4b7a19924e0，model gpt-6.1-sol，源/结构/native指纹绑定。唯一role诊断q19/prompt/2，allowed_roles为option/question_heading/question_stem；0missing/687extra，七owner为mg2/q19/q20/q20_1..4。该文件只保存元数据，非可采纳提案。
- tests.log：33项定向PASS，无跳过。含真实形状的合成fixture：非法question-owned material_title+稀疏索引，服务冻结原拒绝proposal不变；合法受限修复仍须完整compiler通过。负例覆盖source/context/model变更、GET失败、old SOURCE_CHANGED/缺roles区分、超大index、nested path、owner/action/context/label/其它role变更、重复/额外roles、part原子跨位、rId/资产owner/shape变更；runtime仍传frozen metadata/coverage/owner合同/原拒绝反馈。
- 维护文件全部低于200行；反馈156行、候选29行、role合同20行、native_semantics137行、semantic_rebind131行、新测试162行。

未执行新真实采纳/学生出卷/浏览器/Word/PDF验收；本报告是实现与离线验证，不能当DEV-11产品验收通过。
