# DEV17 已完成蓝图显式继续：后端离线

接口：POST /v1/workbench/sessions/{session_id}/resume-generation-from-plan；JSON为plan_job_id、plan_hash、layout_mode(reference|native)、authorize_generation严格true。必须If-Match和Idempotency-Key，本机教师权限。没有standard排版或空版式回退。

不调用advance/update_spec/PlanningService.start，不重新规划；只复用已COMPLETED规划任务及已confirmed蓝图。校验planning result与canonical blueprint的hash、slots、canonical spec、spec_revision、原模板confirmation与current template version及冻结generation_mode。保留reference/native既有可信freeze路径，原件完整性/布局/source绑定不通过即拒绝。

事务锁session、规格/蓝图、revision、planning、template confirmation、原件与当前generation；重新比较完整读快照和原If-Match。仅新任务路径同事务插generation/outbox并链接session；任何漂移回滚。既有同参数job无论QUEUED/RUNNING/RECONCILING/UNKNOWN/FAILED/COMPLETED都返回原job，无新dispatch；不同mode/layout/spec/plan/session或同key不同请求拒绝。同key原请求版本允许对已创建job回读，其他旧版本拒绝。

plan-resume-regression.log：38项PASS，包括14新增guard/repository/service/真实FastAPI路由测试与原reference/native/generation调用方。plan-resume-code-lines.log：0维护文件超过200行。bug-search留于plan-resume-bug-search.json。

代码只新plan_resume*.py、workbench_plan_resume_routes.py、相应tests与main.py两行注册。无实时DB修改、模型调用或服务操作。真实网页/当前化学卷继续尚未验证，不能将本离线报告当业务完成。独立budget review待回。
