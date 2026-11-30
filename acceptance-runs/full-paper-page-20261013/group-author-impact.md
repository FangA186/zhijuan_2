# DEV-09 材料组最终设计输入影响说明

关联BUG-20261014-007；分支main，基线HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879。
用户要求完整出卷并仅修必要问题；主代理明确仅授权author_input/Skill与定向测试，不建立单题重生成功能。

## 实际影响
仅services/exam/generation_context.py作者材料组输入副本纠正子题语义考点：最终design_brief存在时继承父knowledge_ids/target_topic，保留kind/source_kind/分值/编号/材料绑定；不修改冻结蓝图本体。
Skill和输入文字明确组设计优先、两篇对比需跨篇设问、文言翻译仅采用组内指定文言、断句目标在全部公开位置无正确标点。
不改契约/允许范围/验证器/费用/模型/数据库/权限，不重启正在执行的其余组。

## 验证
初始3项修前2失败；追加同类识记填空防泄题检查后，修后连同既有语文/英语输入及隔离测试共13通过，见group-author-before/after.log。
输入一致性被测试；模型以后能否遵从比较和防泄题文字仍需要真实题面核对，不能以提示词通过当学科质量通过。
当前已有slot006产物没有被本补丁追改，主代理拟使用现有版本化修订服务并保持REVIEW。

## 恢复与后续
如需撤回，仅撤销本次输入适配及Skill说明；不覆盖其他修改、不回写旧题。
已存在单题regenerate入口仍为拒绝同步调用的stub；没有创建新队列或通过直接reset覆盖旧candidate历史。

主代理明确授权追加slot007同类识记/默写填空防泄题说明：同组共享材料或其他公开题面不得给出目标答案，引用对应目标应挖空；实际slot007修订由主代理进行，本代理未改产物。

直接调用方复核后，规范化提为final_group_design纯函数，作者及reviewer发送payload时共用；不改ctx原slot以维持question_revision_id随修订更新。新增一致性测试，最终13项通过。初始fixture错误已修正且保留日志。

## 当前试卷版本化修订与成卷证据
主代理确认最终23/23完成，slot006与slot007经既有revise_candidate版本化人工修订为revision2，旧检查/审批失效，其他6组保持revision1。随后仅本地_render重新生成文件，无重跑模型。学生DOCX/PDF通过页面预览与下载，PDF11页逐页视觉检查无缺字/重叠，final/file-checks.json检查全部true且题数23。最终API、Worker、Scheduler重启ready后，页面刷新仍成卷v24且PDF预览正常。
证据：question-correction-receipt.json、final/file-checks.json、15-final-pdf-preview.jpg、16-final-after-restart.jpg。输入新策略本身仍仅离线验证；本卷现有内容来自版本化人工修订，overall保持REVIEW，不宣称重新盲解或学科正确性PASS。
