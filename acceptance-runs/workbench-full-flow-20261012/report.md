# 对话式完整出卷验收（进行中）

日期：2026-10-12；任务 DEV-09；Bug BUG-20261012-005。

## 当前结论

IN_PROGRESS。离线与隔离库检查通过，真实全流程仍在执行；没有签署整卷 PASS。
当前会话 e20db5f3-f312-5238-8e12-7565759cca9d，角色教师，Chrome 实际页面 127.0.0.1:3002，API8000，本地库 zhijuan_local，真实 Hermes/GPT Responses 中转。

## 批准的试验要求

用户要求规格、模板确认、规划、整卷和文件全程由对话推进，不加流程按钮，并验收到成卷。
年级九年级、人教版，其余参数用户委托选择。选人教版2022课标修订九年级上册，Unit1—3，120分/76小题/90分钟，浙江杭州，A4单栏12磅。明确5道听力选图改同分值文字选择；只要文字听力题及独立教师稿，不生成音频。
登记词表116—118页仅作为参考，不能称为Unit1—3全部词汇覆盖。完整自然语言见 teacher-instruction.txt / teacher-instruction-clarified.txt；没有注入隐藏教材ID或规格JSON。

## 已保留的真实失败

1. 页面第一次发送v10→v12：命令准备失败，未请求模型。只读复现 UndefinedColumn:generation_job_results.revision。本地库缺现有007迁移；应用已有增量迁移后302条旧结果保持，纯请求准备通过。见local-migration-readback.json。
2. 第二次发送v12→v14：Hermes run_e85821fb42d34b0ab26a3341804178e0完成，账本889 SUCCEEDED，26814 tokens。服务端旧final_payload操作列表遗漏advance_workflow导致误拒。修成读取同一命令schema，3个边界回归通过。只GET已有run可重解码SUCCEEDED，没有再次模型请求。
3. 复用该completed提案执行，v15明确REJECTED：模型把Unit1—3当册次，真实目录要求上册。没有以人工构造JSON伪造成功。随后真实页面第三条自然语言澄清初三/上册/考查单元/词表参考页，v16入队并执行。根因和失败记录保留。

## 验证边界

代码预验收与测试结果见 astra-review.md、regression.log、integration-attempts.json；模型fake隔离库测试与真实业务验收分开。latest finalpayload/helper/diagnostics15项、相关边界14项、native terminal/reconcile/legacy/projection/context8项通过；维护代码200行门禁通过。

待验：真实模板确认→规划→逐题生成→本地文件→学生/教师分离；76小题与12000score_x100、文件下载、桌面与窄屏、刷新/SSE、控制台、其他会话隔离、真实账本用量和质量检查。

## 实际继续推进（待整卷终态）

受限规范化仅允许advance_workflow的完整changes/english_config对象加exact3bool尾部，重复键/截断/未知尾部/双sidecar拒绝；不补业务值，回写规范化参数后仍走真实规格/目录/模板/授权校验。相关decode→executor与安全用例通过，独立复核GREEN。原失败保留。

既有native run_5265c4aa203442db9eb49511dbe7c838仅GET恢复，正确初三stage_year3、上册、词表116/117/118；本地确认兼容修正后v20保存spec revision1，模板确认通过并自动准入规划e0b2f2c5-7ee8-4f52-9695-0084335af70e。规划native真实完成后v21后台准入generation e0e72a9b-f6f0-4320-8695-7d28253a3ead，19组/76小题，12000score_x100。没有点击模板/规划/生成流程按钮，没有重新解析附件。

API反馈增补从受信任务metadata投影“编写题目/独立盲解/检查题目，第N/19组”，不读取activity.message/data。8项projection/envelope检查PASS。仅API受控重载期间375×667曾显示500，保留astra-generating-narrow.jpg；worker/scheduler与已接纳模型不中断，稳定后8000/3002均200，浏览器一次只读重新读取恢复，见astra-generating-narrow-current.jpg。不能宣称零网络错误。

## 本次验收检查点结论

真实整卷未通过：当前session v22，generation e0e72a9b-f6f0-4320-8695-7d28253a3ead仅保存7/76叶子题，均为REVIEW；第4组author repair2 native run_e7bb884e9b6b4e1c8d32fcc474391f1a返回failed/HTTP502 upstream_result_unknown。预算913 UNKNOWN，native usage缺失，不默认零费用，不重发。已向用户请求允许保留未知记录并另开完整验收批次，尚未答复；暂停依赖新付费的操作，原状态保持RECONCILING。

账本baseline888之后共25次调用记录：24次HTTP/model response SUCCEEDED（不代表业务/题目检查PASS），369070已知tokens，1次UNKNOWN；金额未核定。见live-reconciling-checkpoint.json。保存题目仅作为待复核草稿，不发布，不制造审批身份。

实际空材料组误拒修复：author路径以可信output_skeleton唯一local_id对齐，仅删除应缺省却被strict envelope填空的material_group_id。共享组、不匹配ID、重复skeleton ID、children异常保留交给schema。6项反例与保真检查通过；实际已完成author仅GET解码shape通过，private和其他public保持相等，未将它直接保存成最终题目，仍须盲解/检查。Astra限定复核无阻断，代码已重载。

SSE恢复实际PASS：375×667只点一次读取后，新/events GET200，snapshot v22，再自动GET session200。见astra-reconnect-network.json和astra-reconnect-narrow-pass.jpg。API受控重载500和旧组件树HMR异常证据保留；fresh load正常。不宣称整轮零错误。

隔离检查：全局current草稿（含其持久版本）与模板选择、另外3个历史会话均与baseline相同，见isolation-readback.json。第一次比较误用了state-only而baseline是(version,state)行，失败保留；按原形状比对后指纹精确一致，未回滚或改写任何数据。

学生PDF/DOCX及独立教师听力稿PDF/DOCX的真实最终生成、下载、渲染/翻页/泄漏检查、全部76题的检查与人工学科复核尚未完成。专用PG/fake的4文件生成测试不代替本次实际文件验收；任务和全流程Bug保持IN_PROGRESS/OPEN。

Bug006（事件恢复）和Bug007（作者空元数据）分别限定关闭，Bug005完整业务验收保持待处理；三卡均经Notion MCP写入并回读，notion-readback.json记录同步指纹。未提交、推送、清库或公开发布；本地只补已有007增量迁移，302条旧结果保持。
