# DEV-09 栏目内容与待补署名影响记录

任务：DEV-09 / FEAT-CONVERSATIONAL-WORKBENCH；Bug：BUG-20261014-005。
分支 main，HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879。工作区已有他人未提交修改，本次仅修改 planner.py、exam-planner Skill 并新增 test_planner_template_policy.py。

用户行为：在保留参考卷大题结构和分值的前提下，按教师范围安排栏目内容；姓名未给出时提示待补，不阻断学科蓝图。
保持不变：大题数量、ID、顺序、题型、分值、允许考点、真正 conflicts 拒绝、模板约束及渲染标题。

## 实际影响
- services/blueprint/planner.py：仅 planning_input.counting_policy 新增栏目内容和署名说明；bind_design 无改动。
- skills/exam-planner/SKILL.md：对应语义说明；已有 Skill 哈希机制记录新版本。
- tests/test_planner_template_policy.py：4 项定向策略与结构/冲突回归。
- 调用方为 services/worker/planning.py；契约、数据库、预算、工具权限和渲染器无修改。
- 不引入自动重试或新增调用。主代理按当前出卷授权执行一次真实规划重试，用量见 blueprint-success.json。

## 验证结果
- 修前新增4项中2项失败：metadata-policy-before.log。
- 修后相关25项离线检查通过：metadata-policy-after.log；独立测试代理复核通过。
- 主代理重载API/Worker/Scheduler后，页面规划 b83140fd-b302-4b0f-8fe6-03faf966c046 COMPLETED，8顶层/23叶，100分，标题纠错4；summary只提示署名待补。
- 已进入生成阶段，见09-generation-started.jpg；此记录不认证整卷或学科正确性。

## 决策与恢复
批准依据：用户要求通过当前页面完成整卷、只修必要阻断；主代理明确分配并复核策略调整。
恢复：如需撤销，仅恢复本次两处策略说明并重载读取这些说明的服务，不覆盖他人改动；已产生的模型费用不可撤销。
后续：沿现有生成任务观察，教师姓名仍需后续补充；无完整成卷通过结论。
