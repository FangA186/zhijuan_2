# 本次影响

任务：DEV-08；main，已有大量用户未提交修改，逐文件增量编辑。
改变：本地参考卷预览、语文教师偏好可选、去掉重复底部提示、服务托管。
调用方：WizardStepScope/ChineseScopeConfig/规划hook/Sidebar/Footer；TemplateUploadPanel调用LocalTemplateFilePreview；新增preview-file路由复用文件验证和隔离转换器；模板冻结调用方移除空值强制绑定验证。
共享影响：template_slots为未指定诗文/作文提供教材年级范围；planner保留原槽位约束；author_input区分真实诗文和原创现代材料。指定篇目/作文仍沿用原绑定与检查。新增API写入contracts/template-document-api.yaml。
无数据库迁移、工具权限或框架变化、无模型调用。重启已有Worker前确认专库活动作业和待投递为0。
批准：2026-10-09用户直接请求；见DEV-027追加决策。
结果与未测：见report.md；27Python/10frontend/build/200line/diff通过；实际桌面375浏览器；默认新题教学效果未测。
恢复：只还原本次差异，保留此前用户改动；服务使用本机.runtime/dev08-serve.zsh按原数据库和vhost启动。
