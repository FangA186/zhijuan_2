# DEV-08 / BUG-20261005-005 真实检查DTO呈现修复

2026-10-05；前端代码已冻结并通知独立Astra执行实际浏览器复验。此报告不替代浏览器、数据库或模型验收。

主代理从本地8018 API实读发现：当前编辑后的q01检查没有legacy blind_solve且canonical blind_evidence=null；q03/q05有canonical blind_evidence而没有blind_solve。前端ApiCandidates原样返回，但ExamEditorEvidence直接读取validation.blind_solve.is_same_model/duration_ms/derived_answer，切tab会崩；同一DTO错配也让rule_checks的canonical evidence_summary没有正文可见。

已先运行DEV-08 Bug检索，收据evidence-dto-bug-search.json；然后新增frontend_evidence_dto.test.mjs，修前5/5 FAIL并保留evidence-dto-before.txt，其中材料组/单题canonical响应产生TypeError: Cannot read properties of undefined (reading 'is_same_model')。测试全部是合成字段，不使用真实题干、参考答案或模型调用。

修复使用最小独立ExamEditorBlindEvidence组件，不改ApiCandidates、不添模型schema字段。UI首先使用canonical blind_evidence；explicit null不会回退可能过期的legacy blind_solve。null/缺失说明“当前版本未重新盲解或证据缺失；旧证据已失效”。canonical材料组只显示实际model、same-model关系、整体和children比对；没有derived_answer不补造答案。只将有限且>0的duration_ms当作报告值显示，缺失或默认0显示未报告。模型比对明确不能替代数学证明或教师审核；同模型标签不称双重验证或独立推理隔离。legacy blind_solve仅兼容显示为“模拟 / 旧格式”，不计真实盲解验收。服务端给出的简短可核验steps可显示，不增加推理内容。

validation types改为同时表达canonical与legacy DTO：blind_solve可缺，blind_evidence可null且仅定义实际可选字段、children比对；不作默认值normalize。最小共享ruleEvidenceSummary优先显示evidence_summary，兼容detail/evidence，均缺时明示摘要未提供；ExamEditorEvidence与ReviewChecklist全部对应调用方已改。智能检查说明与“防篡改指纹”措辞也更正，哈希只表达版本内容身份。

验证：evidence-dto-after.txt记5/5 PASS；build-dto.txt为tsc+Vite构建PASS；code-lines-dto.txt为0维护文件超过200行；对应已跟踪diff --check PASS。最终全量前端回归73/73 PASS、0 skipped，见all-node-tests-dto.txt。独立Astra负责在真实q01/q03/q05上切盲解和证据tab、检查控制台与desktop/narrow布局。

影响文件：apps/web/src/pages/exam-editor/ExamEditorEvidence.tsx、ExamEditorBlindEvidence.tsx、apps/web/src/types/validation.ts、apps/web/src/lib/validationPresentation.ts、apps/web/src/pages/review/ReviewChecklist.tsx、tests/frontend_evidence_dto.test.mjs。本次没有后端、数据库、计费模型、发布或Git写操作；BUG005记录、Notion回读与任务finish由主代理整合，禁止把尚未实测的浏览器能力登记完成。
