# DEV-11 学生卷部分失败的显式失败题恢复

2026-10-20。后端离线范围OFFLINE_PASS；实际恢复由root经老师页面操作，本代理未发模型/重启/写实时数据库。

## 入口与边界

- `POST /v1/workbench/sessions/{id}/retry-failed-generation`，仅local_teacher；严格JSON `generation_job_id`、`authorize_new_call=true`，要求当前If-Match和新Idempotency-Key。新按钮明确可能再次计费；不重新规划整卷。
- 当前session.task和workflow.generation_job_id必须同时指向该student_only原生生成job，job必须PARTIAL_FAILED，其他槽只允许READY/REVIEW_REQUIRED/FAIL；任何活动或UNKNOWN拒绝。
- HERMES_FAILED失败槽先可信GET原绑定author/repair run，必须同run/model明确failed、非partial/interrupted且无output；不使用“fast response/likely rate limited”文案推断429或零费用。已有确定性FAIL候选或非作者失败统一拒绝，保留现有结果，需独立版本化修订流程处理。
- 事务锁exam/session/job/spec/blueprint/native source/失败结果，复核完整job snapshot和session版本，规格/蓝图及freeze_native与冻结引用一致后CAS。只FAIL→PENDING/resume_attempt+1；READY/REVIEW_REQUIRED不改，不重新调用已好题。completed_slots重新统计已好槽。
- 新请求引用含`:resume:1`，Hermes请求键按新ref生成；旧run_refs各phase key保留。唯一outbox使用dispatch:new-job-version，同key排队后重读幂等，其他key或并发状态变化不能重复排队。
- 私有`failed_generation_retries`只保存白名单旧run/phase/ref/实际usage或unknown/原failure code、授权/时间/version；不复制checkpoint、正文或推理。该审计字段从普通job API排除。旧usage和费用未知不转零/已知。
- 最终范围仅无candidate且可信native failed的作者失败；不写候选历史、不调整result revision，不触碰任何result。曾考虑确定性FAIL历史归档，但revision无法直接代表来源，根决定本轮排除该分支，避免误标teacher_edit。后续需独立版本化修订流程，不能通过此入口覆盖既有失败候选。
- 旧通用resume对scoped student_only拒绝RECONCILING/FAIL/活动等旁路；仅真正PAUSED且未调用的PENDING无run_refs/无failure仍可正常恢复。legacy current/full流程不改。

## 证据

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_failed_generation_retry tests.test_failed_generation_retry_boundaries tests.test_generation_reconcile_safety tests.test_student_workflow_mode tests.test_student_result_recovery tests.test_semantic_retry tests.test_semantic_retry_boundaries -v
.venv/bin/python tools/check_code_lines.py
```

最终38项PASS，无跳过，日志tests.log；200行门禁PASS，见code-lines.log。

覆盖空candidate完整服务正路径；同key仅一次GET/一次outbox；只FAIL新ref、好题/旧refs/activity保留；nativepending/partial/model/run/output拒绝；spec/plan/session/job/CAS冲突；queued后幂等；已有确定性FAIL候选被拒绝且保留；metadata无正文/部分usage不冒充known；可信eligibility；StrictBool/ETag/key；旧resume旁路和安全PAUSED恢复；privateaudit不公开。

只读实际预验：原job `052b2fa2-4030-4db8-9095-3f71a7313a81`为PARTIAL_FAILED，session46、jobversion293；只有slot003失败，其他11 REVIEW_REQUIRED。新投影实际可信GET及spec/plan/native冻结核对返回eligible=true，未写DB、未排队或调用模型。

## 未测

本代理未执行真实事务写入/新恢复、浏览器或新题生成；root需服务重载后实测按钮、单次POST、新attempt ref、旧11结果保持、刷新和终态。离线fake repository不代替真实PostgreSQL/业务验收。
