# BUG-20261005-005 canonical步骤文字续修

2026-10-05；Astra实际English当前题目blind_evidence.steps为四项{text}，截图blind-tab-canonical-fixed-desktop.png中面板显示四条空白；真实DTO见独立验收目录english-content-and-checks.json。属于同一DTO呈现根因005，并非新增模型内容。

检索收据blind-steps-bug-search.json。新增canonical{text}合成回归，保留blind-steps-before.txt（5 PASS / 1 FAIL），修前未显示传入text且重复空“步骤”。仅将BlindEvidence的steps类型补实际text可选字段，展示优先text、兼容legacy description；“第1条…第4条”是UI数组位置，不称provider编号。双缺则说明未提供文本。未改模型、私有推理边界、耗时、API、数据库或其他页面逻辑。

修后blind-steps-after.txt为6/6 PASS、0 skipped；build-steps.txt构建PASS；code-lines-steps.txt为0维护文件超过200行。未重复73项全量测试；映射与types变化由全部DTO局部行为覆盖。功能已freeze并通知Astra保留当前English响应做actual browser四条文字复验，随后保存null验证旧证据失效。本报告仍不代替浏览器结果。
