# DEV-08 上传必填与附加提示词：独立验收准备

执行者：gpt-6-astra high。所有本轮项目均NOT_RUN，待源码冻结与root重载8018后执行。2026-10-05用户本轮明确变更范围优先于旧地区搜索计划；不沿用上一轮真实模型失败作为本轮结论。

环境：专属API8018/Web3002/PG `zhijuan_dev08_acceptance_20260930`；不改常用8000/3000。Astra只写本目录证据。浏览器使用新临时Chrome profile/CDP，1440×1000及390×844，不重试旧拒绝blob或文件权限。模型实生成、审批、发布、物理打印均不执行。

| ID | 本轮要求 | 独立验证 | 状态 |
|---|---|---|---|
| U01 | 前端暂关查找参考卷 | 桌面/390实际向导无搜索输入、发起、重试入口；刷新/等待后无template-search新请求或旧job后台轮询 | NOT_RUN |
| U02 | 后端禁用新检索 | HTTP新search明确拒绝，PG job/outbox数量不增；service/worker入口静态与限定无调用探针，不执行真实检索 | NOT_RUN |
| U03 | 上传为必填 | 省市有效但缺上传/未确认时不能继续规划/生成，有可见禁用理由；后端不得接受伪造source_kind或历史search模板 | NOT_RUN |
| U04 | 上传原件确认闭环 | 新合成PNG/API上传、原件HTTP预览、active模板在UI可确认并进入下一步；不冒称file chooser通过 | NOT_RUN |
| U05 | 必须是受信uploaded complete confirmed | 未确认、不完整、历史search模板/伪造前端字段均拒绝；服务端读原记录判source_kind | NOT_RUN |
| U06 | additional_prompt可选并有类型长度边界 | 空串可保存；字符串≤4000可回读；非字符串与4001字符拒绝且不改变spec | NOT_RUN |
| U07 | 提示词保存刷新 | UI输入独特教师要求，验证现有草稿刷新恢复；再由真实API保存有效规格后UI刷新读取服务端值。明确不新增独立保存按钮、不点击收费规划。桌面/390可编辑，无搜索字段混用 | NOT_RUN |
| U08 | 提示词改变影响版本 | 新spec_revision、旧blueprint确认/候选检查失效，旧ETag/plan确认拒绝；不创建新收费规划job | NOT_RUN |
| U09 | 受信冻结传递 | 从实际保存的canonical spec读取，验证planning/author/reviewer现有上下文构造接收additional_prompt；冻结副本不随后续spec改变；与模板来源内容/答案隔离边界并存 | NOT_RUN |
| U10 | 零新模型调用与历史保留 | 前后PG任务/outbox/状态元数据对照，无新planning/generation/search运行；历史search读/取消若保留仅用于对账，unknown不改零 | NOT_RUN |
| U11 | 浏览器完整验收 | 1440/390入口按钮/禁用原因/导航/刷新/网络/console及必要截图；正式身份、学生API、整卷APP-E2E不冒称 | NOT_RUN |

相关基线：MIN-03（版本/计划确认）、MIN-N05（旧证据失效）；本轮不执行MIN-04真实模型生成。前一轮final-report只用来定位现有spec8/plan4和隔离现场，不作为本轮PASS/FAIL证据。旧地区检索与现代文生成失败保留历史，本轮搜索关闭是用户明确范围调整。

潜在验收注意点：只删搜索组件而留下useTemplateSearch自动轮询不够；只禁HTTP而service/outbox旧worker仍可创建新外部调用不够；只相信客户端confirmed_template字段不能证明上传来源；additional_prompt必须进入canonical schema、持久化、版本hash和冻结作者输入，不可仅存在UI sidecar。

2026-10-05 root确认验收保存方式：沿用现有草稿与规划前save架构，不新增保存配置按钮；UI输入/刷新查草稿，API保存/刷新查服务端持久化。规划按钮不点击，冻结输入用fresh-code上下文构造检查，不冒称真实规划任务。
