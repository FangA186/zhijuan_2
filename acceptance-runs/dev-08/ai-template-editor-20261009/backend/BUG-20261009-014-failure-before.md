真实首次解析失败证据（细节不覆写）：`acceptance-runs/dev-08/ai-template-editor-20261009/astra/live-first-attempt.md`。

- Parser run：`run_516bad2f84104db2bd255dd992c00948`，job `efe11884-c08d-4c05-a1ec-6a61860f00a0`
- 状态：FAILED / `HERMES_OUTPUT_INVALID:SchemaValidationError`，第1/22段；草稿仍v1，无解析结果。
- 已报告真实用量3061 tokens；没有把失败记为零用量或重发。
- 根因：provider parse schema的`document`只有文档抬头，不接受完整TemplateDocument v2；实际输出外层`document`下是sections/materials，而worker按完整v2结构读取。旧merge还读取错误层级`document.blocks`。
- 未复制或保存原始模型输出、题干、答案、推理、key或DSN。旧Astra记录完整保留，后续修复另用新job验证。
