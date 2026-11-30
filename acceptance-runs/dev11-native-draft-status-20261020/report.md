# DEV-11 当前学生草稿状态文案

范围：清除成功重新生成文件后遗留失败状态；只把身份与快照精确匹配的当前native REVIEW学生卷显示为草稿。不修改生成内容，不声称版式或题目质量通过。

修前：主任务报告官方任务a25e7f32-d3d9-40c8-9083-a9ebee2ea449已COMPLETED且文件登记成功，但workflow.summary仍是参考版式/空间检查失败文本；文件胶囊只用legacy reference_layout.render_files判断，native REVIEW文件被错误称为历史排版。

修复：generation_reconcile._render成功后保存新的summary，并删除failure_reason/failed_stage。公开文件投影仅在当前COMPLETED学生模式job、workflow file_job_id/generation_job_id、文件job/version/session/exam、确定性生成asset ID、native结构/语义/源/manifest快照完全匹配且报告REVIEW/accepted=false、对应产物hash存在时添加current_native_draft=true。前端显示“学生卷草稿，版式及题目待复核”。不匹配及历史产物维持原提示；没有FIT/PASS或publication批准转换。

10项定向测试PASS，覆盖成功清除旧失败、保留REVIEW/accepted=false、错误job/version/asset/source/结构快照和非REVIEW拒绝，及原失败并发保护和安全snapshot投影回归。前端build PASS，200行门禁PASS。

本代理实际只读官方文件投影：PDF259dd749-8a34-56a0-bf88-4723d55a57f1与DOCXc9e251a8-382c-5497-9ffe-6283e9706a03均current_native_draft=true；未写业务数据库/重启/调用模型。主代理负责用正常重新生成文件服务更新持久workflow并实测浏览器刷新、下载与窄屏；本报告浏览器未验证，不计APP-E2E。

质量边界：主代理实际视觉审核尚未通过90分目标，表格语义/阅读顺序存在问题，BUG-20261020-002保持独立OPEN。此文案修复不代替视觉验收、答案核验或发布批准。
