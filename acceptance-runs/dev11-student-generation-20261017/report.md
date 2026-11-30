# DEV-11 学生题面生成离线证据

2026-10-17。范围：学生卷专用生成合同、Hermes路由、确定性检查和既有worker传参。只运行离线假适配器/内存仓库测试；真实模型请求、数据库写入、服务重启、提交/推送均为0。没有网页验收、真实题目质量或文件排版验收。

## 实现

- `generation_mode=student_only`绑定冻结规格，顶层job由`validate_job_mode`校对；旧缺字段保持full，不改变原完整模式输出合同。
- 专用StudentCandidate根仅`public`，沿用PublicQuestion准确递归合同，private/答案等额外字段一律拒绝。独立student-question-author skill及student_author受信Hermes角色，严格输出/HTTP末态校验均接入。
- RunRequest角色为student_author，现有author记账phase/task_ref保留，以兼容修订配额、事件落盘、恢复和实际用量。不会调用solver/reviewer；context主动拒绝该模式的其他角色与schema。
- 结构、唯一ID、冻结题型/子题数量/分值/材料组/顺序、资产hash、原创性、同卷重复与已有英语范围检查实际执行。内容范围、来源/教材适用性和语义正确性保留REVIEW。答案/数学真值/盲解/reviewer的status保持REVIEW、execution_status明确NOT_RUN，overall最高REVIEW，不取得正式发布PASS。
- 已知完成但不合法的输出最多2次修订；UNKNOWN/CANCELLED不重试；拒绝输出的private内容不会带回修订，含private的外部修订上下文在调用前拒绝。真实用量沿用GenerationContext，未合成费用。
- 学生听力缺公开音源合同，显式STUDENT_LISTENING_SOURCE_UNSUPPORTED，不生成教师稿。学生draft schema已同步原生排版worker新增的算筹/拼音/思维导图/对话图typed语义，public-only materialize直接接受信资产接口；拼音从假作者输出到真实受信PNG并经hash校验的组件链已离线验证。图的实际命题质量与页面端到端仍未验收。

## 当前检查

`.venv/bin/python -m unittest tests.test_student_generation tests.test_student_generation_worker tests.test_student_generation_privacy tests.test_generation_pipeline -v`：23项通过（10学生边界+3worker接线+6隐私/图组合/native shape+4既有pipeline）。覆盖递归合同、private拒绝、角色分流、usage、checkpoint、有限修订、未知不重发、取消、版本hash、受信三图PNG组合链、原件/source/private字段不进模型输入、作者伪asset失败、冻结mode错误零调用、worker→QuestionService→student generation实际接线、public-only落盘传参与完整旧模式worker兼容。

`tools/check_code_lines.py`：0个可维护文件超过200物理行。受影响已跟踪文件`git diff --check`通过。

扩大检查保留失败，不放宽既有用例：`test_strict_json_output`一项预期DeepSeek `/beta/chat/completions`，现场历史路由为totokens Responses；`test_hermes_adapter`两项预期DeepSeek health/调用，但现场已有totokens/UNSUPPORTED_PROVIDER。其余所运行回归通过。该偏差在既有接入计划已明确，本次未切换生产供应商或更新这些断言。

## 限制

OFFLINE_PASS仅适用于上述边界断言，不是Hermes真实运行、来源理解、学生可答性、Word/PDF、APP-E2E或付费答案能力验收。DEV-11整体继续IN_PROGRESS。统一任务影响记录/交接/finish由主代理汇总，不以本组件报告替代整体门禁。

作者上下文已改逐字段白名单，不能继承完整模式把整个spec/slot发送给模型的风险。原件/source、模板快照、英文词表OCR页面及未知字段均不发送；教师明确授权provided_materials可传公开text。学生结构骨架独立构建，不创建答案占位符。

原生content requirements采用路径/类型/容器/不截断策略白名单，限定公共schema索引上限。作者输入骨架实际分配题干块、选项ID及表格形状；物化后按同一冻结路径做NATIVE_COMPONENT_SHAPE检查。白名单仅防止未授权来源字段传播，并不证明design_brief/教师补充要求等自由文本不包含原文；这些文本仍按既有来源解析职责、引用授权和原创性检查处理，不宣称纯字段投影构成语义去答案证明。
