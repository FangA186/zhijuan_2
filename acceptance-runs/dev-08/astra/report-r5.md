# DEV-08 Astra 独立验收检查点（五）

执行者：GPT-6-Astra。继续同一隔离环境 API 8018、Vite 3002、数据库 `zhijuan_dev08_acceptance_20260930`。**application_verified=false；完整验收尚未结束。** 本检查点保留此前报告与全部 FAIL。

## 新增实际通过

- `api-scan-and-english-astra-r2.json`：实际 API 上传三项 PASS。新纯图片双页 PDF 经真实本机 OCR 得到两页完整正文、题号与分值，两页 HTTP PNG 均 200；第二页空白对照明确 `PDF_OCR_NO_TEXT`、missing_pages=[2]、complete=false；真实 OOXML 英文陈述式选择题完整识别。未确认新模板，current-selection 不变。
- `answer-only-prefix-source-astra-r2.json`：新上传“上海市高一语文参考答案”专册 complete=false，隔离确认服务拒绝；真实当前指针未改变。此前两份网络 PDF 的当前 parser 独立重解析五项 PASS 见 `search3-source-reparse-astra-r3.json`。
- `chrome-teacher-answer-binding-astra-r2.json`：BUG038 实际桌面/390px/刷新 PASS。三个答案的显示哈希逐一匹配实际 API canonical solution；评分分项分别为 0.6+0.4、0.6+0.8+0.6、2.5+2.5+3+2。材料组子题继承组 REVIEW，无“检查状态未知”；实际13与计划16分开，作文标签正确。学生模式无答案/评分 DOM，也不含完整私有答案文本。新 Chrome tab 的完整刷新窗口16次 GET、0 POST、无截断；控制台无错误。
- 旧 Chrome tab 的 debugger attachment 失效；按 Browser Use 文档在同一 Chrome 建立新的普通 HTTP tab `1595129818` 恢复。没有切换浏览器以绕过安全策略，没有访问旧被拒 blob。

## 第二轮真实中文命题

第五轮 UI 规划 job `a4b7e456-c6fb-44b7-9002-8fd7c2f4cd25` COMPLETED，plan `plan_2d6032bd70b74ddeac623283a2c9845f`、plan_revision=3、spec_revision=6。独立十项检查 PASS：新 rationale 正确按3/3/10分描述，子题目标为文本理解、识记和表达，没有数学“运算”目标；教师的篇目、分值和作文限定词保留。见 `chinese-planning-round5-verified.json`。

实际 UI 确认新蓝图后，generation job `3cd5357f-01b9-471c-8087-31c6bc6204b5` COMPLETED，三个生成单元全部 REVIEW_REQUIRED。`chinese-generation-02-content-and-binding.json` 功能九项 PASS：

- 五个叶子题，分值 1/2/1/2/10，合计16；两个材料组属于同一个真实古诗文大题。
- 两组材料明确选择《赤壁赋》，出现相应原文语句，没有第一轮“仿古、非真实引文”替代声明，没有使用未选《劝学》。全部材料/子题 ID 绑定一致。
- 作文实际题面保留记叙文、责任与坚持、约600字、不得写成议论文。
- 当前可信检查无 FAIL，公共题目树无私有答案字段；reviewer 不再出现 solution_note 合同混用或百倍分值描述。

**教学质量仍为 REVIEW。** 两个材料组选段重叠，原句准确性、设问、评分与同模型盲解分歧仍须教师核对；没有人工裁决、审批或发布。不能以任务 COMPLETED 或模型 no_change 宣称题目正确。

`chinese-generation-02-independent-native-usage.json` 独立核对全部12个 native run：均终态、全部用量已持久化，总计103464 tokens，missing persisted usage events为空。旧任务漏事件已实际修好，但当前 job 终态仍 `tokens_used=null / PARTIAL_UNKNOWN`，仅 `tokens_used_known=103464`。已报缺少终态用量结算；不会把已知 token 总量推断成已知费用，也没有修改旧未知账目。

## 新的实际阻断

1. **学生打印根隔离 FAIL。** 完成卷先切教师模式，再打开导出并明确选择学生 PDF。在同一 Chrome 的 CSS print media 下，五个背景参考答案节点仍全部参与打印布局，均位于弹窗之外，且没有专用 print root。见 `chrome-student-print-background-leak-initial.json/.png`。只进行了可逆的 print-media 样式检查，随后恢复 screen；没有物理打印或保存 PDF。此证据证明打印范围未隔离，不声称已经拿到含答案的 PDF 文件。实现方正在改为独立的学生/教师打印面。
2. **实际持久化编辑 FAIL。** 在共享材料编辑框添加普通教师说明并点击保存，PUT `/v1/exams/current/questions/q01` 返回409：`Persisted result editing requires the versioned revision workflow`。服务端题面和检查证据未变化。见 `material-edit-409-initial.json`、`material-edit-network-initial.json`、`actual-material-edit-baseline.json`、`actual-material-edit-after.json`。需要正确接入版本修订，不能删除保护换取通过。
3. **编辑错误状态 FAIL。** 409之后页面持续“保存中...”且按钮禁用，没有可见失败说明，见 `material-edit-error-ui-initial.json`。我已把仅存在于浏览器的修改恢复为原文并退出编辑，没有再次PUT；模型原结果保持不变。

## 已准备但未启动的后续场景

现代文新合成4分 PDF 已仅上传，template `19742895-ba83-4a4e-a0bf-d06b9ed80aa3`，正文完整，尚需主动核对两个材料子题并确认；见 `modern-template-upload-prepared.json`。英语新 DOCX template `06b7e095-618d-4469-b085-2127e76df002` 也仅上传。它们均未改变现有选择，更不算网络搜索候选。

尚需：打印隔离与编辑版本工作流修后实际复验；完整结果编辑后旧检查/审批失效；现代文原创与英语真实小场景；真实地区完整网络候选及确认；旧规划上下文失效的最终覆盖；最终稳定源码与总报告。正式学生试卷端点和正式发布 PDF/DOCX 仍单列缺口，本任务不发布、不新增伪端点，不把本地草稿打印当作正式发布验收。CTAN“上海某高中”公开排版样卷不能替代地区真卷获取的正例。
