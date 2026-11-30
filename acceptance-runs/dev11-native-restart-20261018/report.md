# DEV-11 参考卷解析及图片绑定续跑

2026-10-18 用户明确授权继续参考卷解析、图片与排版绑定，允许GPT模型调用不限费用。只生成学生卷要求继续有效。

## 实际页面操作
1. 打开原会话8787a839-1b63-5c51-a9c6-b13529634d5a；页面显示参考卷解析结果待核对，修复按钮禁用。
2. 原run_5fef3bbbf12f41499e39e0145e37609a已failed，错误为上下文过大，但没有预算回执。保留原RECONCILING，不将费用推断为零，不重发原run。
3. 点击试卷列表、新建试卷，创建90d500d0-2e7a-54d9-b98a-9e1150918887；通过文件选择器上传同一原DOCX，填写学生卷限定要求，点击发送。
4. 新template c5d1c6e7-f2c8-4f24-acb9-0e300f6b01e9；新job ca1e9fac-1550-47f4-9f51-95848b76512f；真实Hermes run_9b6978409c3148e8b30e8aad5ca11088。
5. 预算代理已记录该新task_ref，request_image_count=8；这证明图片经过native路径实际到达代理，不再像旧调用为0。总8图含答案部分图片，最终学生卷应按真实分节排除答案图。
6. 新源的继续修复授权按template/session/source_revision单独记录到操作员配置。没有放宽未知任务守卫或给生产Agent自行增加预算的权限。

## 环境与验收边界
本地网页3002、API8000、隔离parser8645、预算代理8650。网页教师角色实际操作；用户已免重复桌面/390px专项。解析期间截图01-parsing.png。模型仍运行，未声称绑定通过、学生卷完成或90%排版达标。

## 子代理
GPT-6.1-sol检查未知回执和绑定验收条件；未更改安全语义。主线程Astra负责真实结果核验。

## 新解析结果与受限修复
初次新解析真实完成，预算SUCCEEDED、53560 tokens，8图输入；本地NATIVE_IMAGE_BINDING_REQUIRED拒绝。原始assistant结果未改：xml-p36 action=replace但缺4图；xml-p47思维导图10节点6空白9边正确；xml-p62对话图正确；答案图xml-p145/157排除；student_section_id为空。
BUG-20261018-015补充已replace缺图的源证据限定准入（含pinyin_word_writing同类题型），30项离线回归通过，实际旧结果只读preflight通过。只允许xml-p36四图与xml-p141学生分节，既有图片语义冻结。确切受限段.images观察可以删除，其他分值/时长等未确认事项冻结。
在无QUEUED/RUNNING任务时重载API/worker后，真实页面点击“修复结构绑定”；新job6fe8eadd-b321-4ba9-9469-7479a897a93f，run_518b1d4f344543dfa6e09b84d3d3d1e1。代理request_image_count=4，正在运行，未声明结果通过。

第一次受限修复模型真实完成，59562 tokens；拼音4图精确绑定、2/2/3/2空白与音节数符合原图；student_section_id=xml-p141；原思维导图和对话图语义保留。系统仍拒绝NATIVE_REPAIR_PUBLIC_SHAPE_NOT_CLOSED。独立复算显示q19/prompt/3表格补出4个未绑定单元格（0/0、0/1、1/1、2/1），没有丢失已有atom。原修复plan本就允许q19稀疏表格，但模型未修。下一轮须反馈该实际错误，不能放宽闭包检查换通过。

## 最终检查点（本次解析与图片绑定）
第二次repair job42914643-a15b-4e93-a063-d26d01d3990e/run_f892369e10214291883fe8a9c4df428b已COMPLETED；预算SUCCEEDED，request_image_count=4，71111 tokens。本轮3次调用共184233 tokens；金额未知，不推算人民币。
主线程Astra独立读取保存状态，重跑native_admission/hash与shape_diagnostics：missing_atoms/extra_atoms均空；6张学生图（4拼音、1思维导图、1对话）全部准确绑定，答案分节后的绑定均exclude。源sha与原件一致；xml-p141真实section A3横向23811×16838 twips，2栏，栏分隔线保留。详见astra-binding-check.json。
实际页面刷新后会话v7保持；显示已保存4个大题、26小问、原生模板已就绪。确认要求按钮因必要字段缺失禁用，控制台本次error列表为空。截图02-native-ready.png。

边界：DRAFT_ONLY_READY仅为来源/结构/selector校验，不等于版式视觉PASS。原xml-p2年级+学科同一文本部件仍selector=null且明确unresolved；最终成卷前需补齐合并元数据绑定。教材/范围/总分/时长未确认，若干细分题型需完成规划映射。未生成学生最终Word/PDF、未生成答案、未声称90%排版或APP-E2E完成。原3条RECONCILING保留。
