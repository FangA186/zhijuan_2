# DEV-11 真实网页学生效果样卷

2026-10-19，用户要求继续修复直到出一份试卷；追问要求时用户明确优先看到效果。主线程说明临时演示参数后在网页填写：统编版三年级上册第1至4单元、100分、90分钟、练习。目录有多个统编版本，实际选唯一“新教材-小学语文统编版三年级上册”；地区因页面要求具体行政区，暂按原卷特克斯所在新疆伊犁哈萨克自治州。不是正式教学范围确认，不生成答案。

## 真实操作与修复
- 页面会话90d500d0-2e7a-54d9-b98a-9e1150918887填写表单、点击确认。
- 首次教材名不唯一提示422；完整教材名称解决。全国通用不受地区目录支持，改为源地区用于演示。
- 本机worker/scheduler停机导致jobd8e65654-c772-44c4-bc43-2e0c02d0db3f排队过期；恢复既有local_runtime启动服务。start晚于deadline，未调用模型且没有run；修复本地pre-admission过期错误后经正常reconcile_workbench_message转FAILED，保留旧3条UNKNOWN。
- 页面点击“补齐标题信息绑定”；服务依据已保存三年级/语文与源标题唯一精确匹配，将xml-p2 null绑定到有限context/grade_subject_label；仅对应unresolved删除，版本递增，其余绑定不变。
- 再次页面点击确认触发completion410356bf-e7fc-4230-b962-9102da5c0b79/run_f3d90dfb71ad4bbd94278c20a3d8f69e，模型真实完成10777 tokens，26叶子补齐。最初本地“模板总分无效”：原header总分为空，虽叶子已补齐仍无聚合。BUG003只派生缺失父/大题/卷面合计，对照教师10000硬约束，保留已知冲突守卫；复用同一已存proposal通过正常_apply恢复应用，无再次模型调用。
- 规划job38e19e59-edc3-4b1b-8f01-f3fd74f1af29/run_528e52a0228d4b4faedd46c808851d25已开始。

## 当前边界
主线程Astra负责真实验收；GPT6.1sol子代理完成合并元数据、截止时间、分值合计修复。离线分别47/15/20项通过，构建与行数检查通过。最终文件仍在生成链路，未声明90%排版或APP-E2E通过。

## 规划等待时限修复
规划38e19...因worker/planning.py固定300秒触发adapter取消，native状态cancelled、无输出、蓝图未改变；预算侧随后完成的1007记录26409tokens未绑定task_ref，因此未冒充该job的精确用量。新增显式GET核对服务仅对native已取消、无输出、配置/蓝图未变化的规划标CANCELLED，保留run/旧error/usage并记cost_reconciliation=unattributed，无自动重试。主线程调用该正常服务核对原job后，在页面点击“重新规划生成”，新命令9fbe1e18-2ea4-4687-add0-857659548dd7/run_4f7dcbc1c0ac4063ad37189f5ab74dbd推进新规划997102a2-e1fd-40db-af4c-d3ee6a88629d/run_f0064c875d8d48f79ece9702ba217543。原规划已归档保留。
新规划等待时限1800秒，仅增加等待时间；不增加单任务调用次数，不回写旧任务时限。确认generation队列ready/unacked均0，原worker空闲后发TERM温和退出，替换成现有launchd worker以载入新代码；PID32350已退出，新PID34302，doctor全READY。旧三条RECONCILING未改。

## 学生题目生成与原结果恢复
原生模式数据库入队兼容检查BUG005修复后，主线程经正常GenerationWorkflowService.advance（复用原规划request_key）与_planning继续已完成蓝图，不重规划；真实生成joba25e7f32-d3d9-40c8-9083-a9ebee2ea449入队12单元/26叶子，generation_mode=student_only。
首题原run_5ecfe088c2be4c71be54efd734bafcdd真实completed（9114tokens），但student_author缺少full-author已有的空material_group_id骨架归一，误拒纯public输出；自动repair1 run_53d49a343cbb4d46ac8d12bf66c32573发生HTTP502upstream_result_unknown，保留记录。
BUG006复用既有受限骨架归一，不删除私有字段也不放宽schema。BUG007恢复服务GET原已完成run，重建冻结输入、严格解码、可信学生检查及事务内spec/blueprint/native来源验证，将原候选保存REVIEW_REQUIRED（无FAIL）；没有再次调用原run或修改原输出文本。unknownrepair记录和费用状态保留。随后正常resume_job只继续其余PENDING单元，跳过已恢复首题。
BUG008基于实际首题输出修复题号丢失与A.A.选项重复：仅保留源结构匹配题号、仅消除生成文本匹配的重复前缀。原题干不复制。真实整卷渲染尚待复验。

## 实际交付与验收结论
12/12生成单元、26小问完成，所有已存candidate根键仅public。正式学生Word259dd749-8a34-56a0-bf88-4723d55a57f1、PDFc9e251a8-382c-5497-9ffe-6283e9706a03由正常后端_render登记到同会话。3页A3横向双栏、6图、无物理页外字/图、DOCX正文字符完整出现在PDF、无exact表行，机械门禁PASS。最终行高修复前后首页PNG字节相同；主线程Astra实际查看最终2/3页。

视觉结论FAIL/NOT_ACCEPTED，不能签90%：阅读材料位置与依赖设问顺序错位；评价表格被生成句子碎片填入，缺原表语义；部分主/子题号缺失或重复。这些是语义布局问题，不得通过删除校验、吞内容或缩字处理。BUG20261020-002 OPEN且已同步Notion，DEV11继续IN_PROGRESS。

用户优先要求看到当前实际效果，因此交付明确标注的效果样卷，而非最终合格卷。deliverables/hermes-student-demo-20261020两个文件为已登记产物字节副本，SHA校验一致，未另写题目/答案或人工制作替代试卷。参数为临时演示，不代表正式教学范围批准。

实际浏览器点击新PDF预览，显示三页正文；点击Word下载到Downloads/学生试卷(1).docx，哈希匹配后端。刷新后会话v33仍completed，两个文件显示“学生卷草稿，版式及题目待复核”，旧失败摘要已清理；本次页面console error列表为空。证据current-files.png/page-preview.png/browser-download.json。用户免重复桌面390px专项。未执行答案/盲解，未发布。
