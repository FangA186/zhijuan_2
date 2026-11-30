# DEV-08 必须上传参考卷与附加提示词：前端范围修改

2026-10-05；按用户新授权关闭查找参考卷前端步骤，保留当前上传/确认流程，新增可选additional_prompt。本次是产品范围修改，不以新Bug登记完成。未调用模型、启动规划/生成或重启服务；没有数据库或Git提交操作。

## 用户行为与数据边界

RegionalTemplatePanel不再import或调用TemplateSearchPanel/useTemplateSearch，旧搜索job/pending/prompt缓存不读取、不恢复，也不挂载轮询。搜索相关实现文件保留历史，但没有当前组件调用入口。当前向导说明为“上传本次参考卷（必填）”，结构面板不再提示“上传或搜索”。

必须有匹配省市与当前教材的已确认上传卷才能下一步、规划或启动；确认UI metadata source_kind必须为upload，不能用SOURCE_KEY默认uploaded恢复历史搜索卷。恢复路径实际读取getTemplate source_kind/complete：有效已确认upload继续使用，不要求重传；search/unknown/incomplete拒绝，clear本地确认。新上传clear旧确认和preview，须主动确认新的参考卷。

source_kind仅前端核实后的UI metadata；canonicalTemplateReference始终剔除，服务端仍独立按受信模板记录source_kind检查。save返回规范引用的ID、版本、确认和地区值完全一致时，保留已核实upload metadata，避免保存后UI丢来源门禁；地区对象key顺序不影响值比较。服务器换引用时不保留旧来源标记。

第二步新增“附加命题提示词（可选）”，原生textarea maxLength4000，明确只用于命题、不能覆盖已选范围、参考卷结构、题数或分值。输入沿用useFoolproofSetupBase.setSpec的localStorage草稿，刷新恢复同字段；不新增独立保存按钮。既有规划前saveExamSpec序列化顶层additional_prompt并trim；API读取响应保留字段。修改清preview，旧previewSpec指纹不匹配；手工调用确认/启动handler也守上传与长度门禁，不仅disabled按钮。超过4000的旧草稿不能规划/继续。

## 验证

局部直接及相邻15项PASS、0 skipped，focused-tests.txt包含：旧pending搜索缓存挂载0search请求/轮询、已有upload恢复、历史search不能被浏览器来源标签改为uploaded、来源元数据wire剔除及引用变更不保留、新增上传须新确认、additional_prompt UI4000限制/范围保留/旧计划失效、本地草稿刷新恢复、API序列化/服务端读取往返、旧search与超长提示不能调用规划保存或开始生成。全部为受控本地mock/SSR，不触发真实付费调用。

前端tsc+Vite构建PASS（build.txt）；前端维护文件0超过200行（owned-code-lines.txt）；对应已跟踪diff --check PASS。首次全仓行数检查仅services/exam/job_service.py 202行（code-lines.txt），后台随后按职责拆分至189行，复查全仓0超过200行（code-lines-final.txt）；保留原失败日志。最终全部frontend Node回归86/86 PASS、0 skipped（all-node-tests.txt），独立于上述局部15项。

actual browser由独立Astra执行，已通知freeze：1440/390px上传必填入口、没有search入口/历史缓存无轮询、附加提示输入与draft刷新；通过现有API保存后UI服务端恢复；不点击计费规划按钮。此报告未自行实测，不宣称APP-E2E、实际UI规划、正式学生API或题目教学质量通过。

## 影响与交接

直接影响apps/web/src/types/spec.ts、types/regionalTemplate.ts、lib/apiBase.ts、lib/templateReference.ts、components/ExamStructurePanel.tsx、pages/foolproof-setup/useFoolproofSetupGeneration.ts、wizard/RegionalTemplatePanel.tsx、TemplateUploadPanel.tsx、confirmedTemplateSpec.ts、regionalTemplateHelpers.ts、WizardFooterActions.tsx、WizardSummarySidebar.tsx、WizardStepScope.tsx、新AdditionalPromptPanel.tsx，以及两个新行为测试与一个最小hook测试harness。后端services/contracts、文档、任务账本和handoff由其他代理/root负责，未覆盖其修改。接口新增additional_prompt已与后端约定max4000，来源metadata不扩张模型候选schema或工具权限。
