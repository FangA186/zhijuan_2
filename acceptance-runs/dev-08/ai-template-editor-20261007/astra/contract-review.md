# 实现前契约审阅

状态：准备阶段。以下是静态审阅发现和开发者回应，尚无本轮产品 PASS。

1. 首版 `TemplateDocument v2` 只有卷名/时长/总分，无卷头说明块或metadata来源。backend承诺补 `document.blocks`、`source_ids`，frontend同步。
2. 首版大题无原文标注分值，无法核对大题标分与子题和。backend承诺补 `section.score_x100` 并由确认门禁核对。
3. 首版每个block强制非空source anchor，与教师新建块不相容；不能为新建内容伪造原件来源。backend承诺允许null anchor，同时保留原有块锚点。
4. OpenAPI文档同目录schema引用误为 `../template-document-v2.schema.json`，已通知修正。
5. 当前 `tools/deepseek_json_contract.py` 对未识别角色默认solver。已要求新增template_parser时也显式拒绝未知角色，避免漏接线路由静默变solver。
6. 现有legacy confirmation允许直接提交 `corrections.structure`；v2必须拒绝旧接口绕过文档确认，同时draft变更必须使旧 `get_for_generation` 确认不可用。
7. 长文档不得以截断实现容量控制。backend拟保留原source ID分段并携带前段尾部材料/未完成题组，稳定ID归并去重；声明使用显式输入字符预算而非tokenizer精确容量。后续需实测跨段source覆盖、材料关系和模型容量，不能凭此说明判PASS。

完整行为仍按 `check-matrix.md` 的 A01-A18，在源码冻结和专库部署后核验。
