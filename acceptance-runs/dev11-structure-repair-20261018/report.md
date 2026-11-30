# DEV-11 单次受限结构绑定修复入口

2026-10-18 当前离线结论：真实已完成原run的最新前检及新请求构建均PASS，可由主线程在页面显式提交一次受限修复。未发起新模型调用、未写数据库、未重启；未生成修复结果，未做页面验收，不宣称APP-E2E或语义通过。

## 入口及授权边界

新增POST `/v1/workbench/sessions/{id}/structure-repair`，本机教师权限，If-Match会话版本，Idempotency-Key，无预算参数，返回既有snapshot。候选投影只查本地元数据；POST才GET原run已完成assistant JSON，禁止读取模型思维。原run HTTP失败、身份不符、partial、非终态、UNKNOWN/RUNNING/RECONCILING、源revision/hash或当前task变化均拒绝准入。

仅当前FAILED/structure_only/native completed且有run_id、未修复过的任务可以申请。hermes_output_valid=false的旧服务误判允许用最新受信验证器重新核验，不改旧FAILED为READY。仅coverage缺失及通用来源证明可限定的伴随绑定缺口进入一次修复。

一个新ParseJobRepository job经原outbox派发，max_calls=planned_calls=1，parent_job_id/parent_run_id链接，repair_attempt=1。原任务与旧费用回执不改。事务锁定session版本/当前task、源revision/hash、原job、同原件既有尝试；同key同请求返回既有job，不再次GET或派发。提交结果未知时提示刷新核对，不自动重发。Worker在调用前和保存前重新核验当前task/source；结果未知沿原机制只读对账。

## 通用修复范围与结果保护

所有非proposal结构字段冻结，包括header/layout/sections/material_groups/unresolved及题数、kind、score。来源字节和全部段/图片几何不改。普通selector变化按owner_targets限制在同一缺失题及其已知父题家族；同owner形状修复不可跨到无关修复家族。bindings数量、顺序和其他字段冻结，只有以下源证明例外。

- 混合图文题干：真实OOXML sectPr分节；同节唯一前置主编号及明确连续下一编号；原question.number_label唯一匹配；前置编号段已replace绑定同owner；原错误blank的answer_space_for一致。模型可将该段改replace并把错误answer_space_for置null；段ID/part数/rIds冻结，非空原文字part必须绑定新公开text，原图精确绑定同owner新asset。已有asset_semantics冻结，仅这些新asset新增符合冻结题型的语义；拼音/思维图空白项必须为正数。真正作答blank及其他段不变，不添加renderer豁免。
- 复合选项容器：同节唯一题号范围、结构choice题型及同owner编号锚点一致；原replace/null的同一part机械证明明确有序A-D标签及安全水平间隔。仅可把该null变为计划给定的精确有序option selector数组，逐个消费公开option原子并保留源字母/间距。不能减少真实选项数或把AB合成一个option。
- 同owner索引/表格缺口：连续prompt索引或稀疏table改成连续公开text，复用源Word表格容器。不能留下自动补表格格子产生的未绑定atoms。
- 缺失学生分节metadata：只有原生sectPr边界唯一、此前存在公开replace、之后所有有内容段均exclude时，可补该精确student_section_id；原件仍不可改。

模型决定新的题干和图语义，系统只验证结构覆盖。DRAFT_ONLY_READY仍带semantic_review=REVIEW、render_fit=NOT_RUN，不代替教师审核或真实渲染验收。

准入前以派生占位绑定验证全部非修复范围manifest/source/selector/type/assets门禁及未受影响owner形状，既有原model响应不修改。修复结果再次validate_structure、冻结差异检查、compile_proposal，再用真实student_generation_skeleton.apply_shape构建形状，public_atoms要求生成组件与全部绑定组件恰好闭包；diagram阶段仅作不落盘asset占位投影用于枚举原子，不生成图片或伪造图验收。

## 当前真实原结果的离线证据

run `run_78d347863fea40e294eec498ac7e372f`，原template `40340a29-0d68-4a99-a64e-9278784b8a6b`。实际GET-only前检PASS，新受限请求离线构建PASS，input_payload为113191字节；0新模型调用、0DB写、0admitted jobs。详见actual-preflight.json。

通用判据实际推导出：q19-1/q19-2缺公开prompt映射；p36/q9与p47/q12为两处错误blank图文题干；p18/q4、p22/q5、p25/q6、p32/q8各一part含明确有序AB，后续独立C；q19/q20存在稀疏table形状；唯一学生源分节为p141。没有硬编码这些ID或SHA。

## 验证与限制

离线定向测试覆盖HTTP本机权限、If-Match/key、幂等重放、GET失败及非终态不admit、结构/分值/真实空白冻结、非关联段落拒绝、同组父子一致性、源节隔离重复题号、题号/owner不一致拒绝、新图精确rId与正空白项、复合选项顺序/owner/题型、稀疏表格/索引缺口、正常原生编译与渲染。详见当前测试执行记录；200行与Bug检查通过。

数据库事务未经真实并发集成验收；API测试使用隔离mock，不代表共享DB已写。前端/snapshot由协作者实现；主线程负责页面、角色、桌面/窄屏、网络/刷新/控制台证据以及唯一一次真实调用后的业务判断。

## 决策与失败路径

最初image-only限制过窄，且全卷重复题号未按源节隔离；主线程Astra直接核对授权学生Word，确认p36为混合文字/拼音图题干、p47为思维图，重复9在后续答案节。依据源sectPr、编号和既有owner的三方证据，调整为可证明的学生mixed-stem局部分类修复，不依据邻近猜测。原卷正文和私有思维未入本报告。

逐门禁预检先后暴露blank/exclude全null数组表示、缺失section锚点、AB复合容器与稀疏表格。BUG-20261018-009仅将blank/exclude且images为空的全null selectors在编译派生副本等价归一为空数组；非null（含空字符串/对象）仍拒绝，不改原提案，不保留exclude内容。Composite合同/渲染由独立协作者负责BUG-20261018-010。新受限修复入口是独立能力，不冒充BUG008修复或真实任务完成。

## 影响

新增structure_repair*.py、API路由；接入structure_runtime/worker、主app路由和已有ParseJobRepository/outbox/隔离template_structure_parser/费用机制。无迁移、无新模型权限、无提供商切换。源和旧运行保留；任何冻结差异或编译/形状失败都让新job失败，不能消耗第二次修复尝试。
