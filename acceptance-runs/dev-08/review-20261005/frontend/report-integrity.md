# DEV-08 审核页真实性与材料组分值修复

2026-10-05；BUG-20261005-006（伪版式/内容指纹预检）及BUG-20261001-038复发（Review材料组0分）。实现已冻结，actual browser由Astra复验，本报告只认证离线范围。

Astra实际Review读到“✓ 预检 A4 双栏印刷与 PDF 导出版面完整一致”“题目 ID: q01 (0分)”“题目 ID: q03 (0分)”。当时q01/q03均有两叶子100+200=300。验收代理提供review-disabled-mobile.png、review-disabled-controls.json作为Review现场，actual-edit-api.json、initial-readonly.json支持材料组快照；因当前规格已切换，修后actual browser仍需另留证。

BUG检索收据review-integrity-bug-search.json。新增frontend_review_integrity.test.mjs先2/2 FAIL（review-integrity-before.txt），证明固定伪hash/✓与材料组0分当前存在。根因：ReviewIntegrity无任何props或API调用，却固定显示sha256/render_sha256和成功字样；ReviewChecklist读取材料组根score_x100=0而未递归累加children。

最小修复：删除固定hash与两项成功字样，明确“整卷版本核验：未验证”“印刷与导出版式核验：未验证”“尚无正式PDF产物或版面预检报告”，提示实际各题检查在服务端清单中。未实现正式导出/预检引擎，未把草稿预览提升为正式产物。ReviewChecklist复用既有questionScoreX100递归叶子合计，合成含嵌套子题100+200用例显示3分；不改变服务端score_x100合同。两个旧测试夹具补children=[]以符合QuestionPublic必填字段，保留其原安全断言。

验证：局部frontend_review_integrity、frontend_review_approval_boundary、frontend_evidence_dto、frontend_template_sections共13/13 PASS，0 skipped，见review-integrity-after.txt；tsc+Vite构建PASS（build-integrity.txt）；0维护文件超过200行（code-lines-integrity.txt）；对应已跟踪diff --check PASS。未重复全量73测试；本轮修改只涉及静态说明与既有递归合计调用，直接及相邻回归范围已覆盖。

修改文件：apps/web/src/pages/review/ReviewIntegrity.tsx、ReviewChecklist.tsx、tests/frontend_review_integrity.test.mjs，及上述两个fixture的必填children。无后端、模型、数据库、服务重启、生成、审批、发布或Git提交操作。BUG006与038记录、Notion同步和任务finish由主代理整合。
