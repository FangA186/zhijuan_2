# DEV-11 v2学生生成约束链只读开发核查

2026-10-20。任务052b2fa2-4030-4db8-9095-3f71a7313a81，本报告是运行中开发接线核查，不是最终产品/页面/题目验收。没有改运行代码、数据库、服务、模型；没有生成/解题/答案调用。证据只保存ID、计数、角色、状态与差异，不包含原卷或生成题目正文。

## 当前快照

readonly-audit.json的checked_at固定本次读取时间：session v45、structure v4、semantic profile v2。学生only job为RUNNING，12个单元；9个已落public结果（001/002/004–010），slot003为FAIL且没有已接收结果，011材料组AUTHORING、012材料组PENDING。进度会继续变化，本报告不将该时间点当最终状态。

## 源→计划→作者的实连

- 源SHA d3e3244fac7e176dd271c5ed00c840d4d7121a1cd293a6758f6cd3dc8298c5e6；freeze_native对当前真实源/结构/profile重算，与job.reference_layout_snapshot精确相等，含semantic_profile_digest。
- profile共134 components、29 numbering roles。实际12个计划单元与job单元的native要求/answer_space/template/group/children逐项相等。
- 使用实际worker相同project_frozen_slot函数得到effective要求：总134、6asset；逐节点经过author_slot公开白名单后要求仍相等，角色/容量/编号/物理表格坐标没有在作者输入过滤中丢失。
- 实际角色总量：question_stem34、option32、diagram6、reading_instruction3、passage3、question_heading7、material_title3、table_header8、row_label6、table_cell14、rating18。response_blank为0，符合该源未独立绑定纯placeholder公开part的事实；不得为了有该role而另造atom。
- worker/jobs.py实际执行effective_native_slot；student_generation.py经author_slot入作者；student_generation_checks.py实际调用component_shape_matches和semantic_diagnostics。核查使用同一受信函数，没有替代作者输出。

## 材料及复合标题

mg1源42–43，映射材料root mg_s4_1（实际slot011的template_slot_id/material_group_id均匹配），先于首依赖源44。mg2源57–107，映射mg_s4_2（实际slot012同样匹配），先于首依赖源108；q16的正式主编号题干源109仍为question_stem/main。

q13标题源48→首叶s4:slot:3/prompt/0，composite编号角色在位。q17前置heading源114与主heading源115→首叶s4:slot:8/prompt/0、1，其中源115带composite编号角色。q20 heading源133→首叶s4:slot:13/prompt/0；完整29个编号角色仍传递，标题本身无编号角色不等于其它源编号缺失。所有复合标题均未投到材料root。

## 已有public结果

9个已落结果都只有public根，没有答案私有根。逐结果使用对应真实effective slot：component_shape_matches全true、semantic_diagnostics均空；原子数逐节点与冻结要求相等，受信记录的NATIVE_COMPONENT_SHAPE为PASS，其总体仍为REVIEW。该检查覆盖这些结果的角色容量/编号/图形约束；没有核对题目正确性，也不代表学生卷最终渲染已完成。

18个rating及主要表格/阅读材料位于仍待生成的材料单元，因此当前仅证明它们的作者冻结约束已实连，**没有**声称其真实输出通过。slot003失败同样没有被纳入“9个结果通过”。

## 未测与边界

未做答案/盲解、教学审核、完整生成结果闭包、实际最终Word/PDF渲染或浏览器验收。旧v1样卷及过去机械PASS不能替代本次新v2最终验收。root可在生成结束后按此JSON元数据再次对齐新增材料组结果并执行后续视觉核查。
