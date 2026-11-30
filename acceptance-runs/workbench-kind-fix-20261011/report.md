# DEV-09：TemplateStructureV1 动态题型校验修复

日期：2026-10-11。既有任务运行的只读现场诊断与代码审查确认，Responses 输出可解码且符合 TemplateStructureV1 JSON Schema；保存前的 workbench 业务校验因第二个固定题型集合拒绝动态 kind。

## 修复

- validate_structure 不再把 schema 允许的 kind 字符串限制为旧枚举；保留原标签与 null，不做题型映射。
- 空白模板与结构快照保留未知类型。模板投影将当前生成能力不支持的 leaf kind 或 null 写入现有 blocking review_items，继续要求教师明确核对；不会转换成 short_answer、solution 或错误出卷。
- 结构 JSON Schema 错误码带安全字段路径；解析worker将经过白名单校验的 Hermes error_code/path 留在错误信息中，不写入模型正文、题目答案或私有推理。
- 现有隐私字段拒绝、ID唯一性、分值合计、材料组引用和版本围栏保持。

## 验证

仅运行 .venv/bin/python -m unittest tests.test_workbench_dynamic_structure_kind：4项纯合成测试通过，覆盖题型标签和 null 保留、未知题型生成阻断、私密字段、重复ID、分值、材料引用及错误字段路径。测试没有连接数据库、读取上传文件或调用模型。

本报告不验收恢复现场 job、页面或题目教学质量。父代理负责用既有完成的 Hermes run 做授权范围内的只读恢复与回读，并由Astra做限定验收。

## 现场恢复与部署回读

父代理未重发模型，复用既有completed native run的原始结构通过修复后的完整验证，精确恢复报告中的job/session：当前v6、COMPLETED、error=null、6大题120分。空白PDF和DOCX已登记，API重启后实际GET均200，保留旧失败回复并追加恢复说明。recovery.json/readback.json记录证据。仍有11项原解析unresolved和生成能力待映射项，不代表成卷已生成或质量通过。浏览器CUA两次因request-header policy载入失败，页面未验证。
