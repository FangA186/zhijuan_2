# 变更影响记录

任务：DEV-14；main，HEAD由handoff记录。已有未提交工作保留，无提交/推送。

用户行为：第一阶段多教材/递归勾选；第二步只确认五类考试字段并查看范围。原上传、历史单教材、公开/私有隔离及版式审核边界保留。

直接模块：curriculum.selection、workbench.curriculum_selection/snapshot/generation_workflow/template_upload_link/structure_runtime/scope_hint、requirements input/worker/catalogue/confirmation/integration/validation/planning_repair/projection、exam spec_validation/student_generation_input/student_generation、blueprint planner、workbench API和前端教材/要求组件。新增类型、复选框纯函数/树、选择汇总、服务端范围保存与输入辅助模块、相关定向测试。

共享合同：exam-spec.schema.json、workbench-api.yaml、requirements interpreter/reviewer Skill；数据仍存既有JSONB，无DDL。每个模型阶段携带全部勾选教材JSON会增加上下文，未估算或承诺固定费用。编程不执行计费验收。

验证：report.md及日志；覆盖旧单教材/新版多教材、范围丢失、ID碰撞、过期hash、部分父级、全选/清空、版本与幂等、角色、持久化和真实桌面/582窄屏。

批准：用户连续明确要求多教材/子章节JSON并完成接入；决策见docs/decisions/2026-10-30-multi-textbook-chapter-selection.md。

恢复：回退代码前保留curriculum_selection及历史任务；不可用只认首本的旧路径处理已保存多本数据。未做不可逆迁移。待独立产品及真实模型多教材整卷验收。
