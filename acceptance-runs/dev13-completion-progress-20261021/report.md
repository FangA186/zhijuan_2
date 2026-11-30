# DEV-13 补齐阶段进度缺失与当前任务诊断

2026-10-21，本机教师Web3002/API8000/Hermes，main，保留所有既有dirty修改。用户询问确认后的步骤是否执行。全程只读原job/run，未新建模型任务、重发原run或改变原失败/用量。API重启前确认全局QUEUED/RUNNING0；仅重载API投影代码，无worker重启。

## 实际执行事实

会话aee87dba-5698-5947-ba35-629c91ce6a28，补齐job817b758c-c23c-4071-9576-96ca5eeedfec，原结构任务f96b648d已完成。此次确认消息触发的是template_completion准备阶段：仅补齐题型和分值，尚未正式命题。创建14:07:50Z，实际开始14:07:52Z（本地22:07:52），Hermes原run311d18c5485d47b19e674ea6588408cc已准入，因此并非未投递或一直排队。14:09:39Z失败（本地22:09:39），同run只读GET200/status failed/completed=false；其受信技术诊断为“Invalid API response after 1 retries: slow response (107s) — likely upstream timeout”。该记录支持上游慢响应/超时，不能从此推算费用为0；没有重试新调用。

## 页面根因和修复

generic workbench task投影未带kind/message_id，completion还处在workflow specification；分析进度组件只接受parse/command而正式生成组件又跳过specification，两条分支均不显示，顶栏将所有活跃任务统称试卷生成中。旧workflow摘要在失败后仍说正在补齐。

新增completion_projection，限定jobID、真实session以及session exam或官方workbench:jobID隔离执行命名空间。只投影template_completion准备kind、本条消息ID、真实时间、受信runID和阶段白名单摘要，无原题/模型输出/私有推理或0/0题数。UNKNOWN保留RECONCILING；终态摘要不再说正在运行。guidance标签改“正在补齐题型与分值/补齐结果待核对/题型与分值补齐未完成”，不把准备当命题。

前端将completion接入现有左侧进度卡，显示排队/准备/等待结果、真实耗时和阶段，不造百分比、题数或流式字数；只有已准入run才称等待AI结果，尚未开始命题说明明确。失败消息已有执行中断时不重复卡，未知不加自动重试。

## 验证

后端16项、前端9项定向PASS，构建/200行PASS。覆盖当前真实隔离exam命名、消息/会话绑定、私有字段拒绝、UNKNOWN不转失败、snapshot/guidance整条投影、completion处于specification仍显示卡和真实耗时、既有parse/断线GET/左右布局。首轮fixture缺header/title失败保留backend-before；改用已有完整结构fixture。首个helper错以为job.exam_id等于会话，实际只读发现命令使用workbench:jobID隔离，收紧明确支持该命名并追加真实正例，未任意放宽跨会话。

实际当前API live-status.json：会话v5/jobFAILED、kind template_completion、真实started/run与原job不变，workflow摘要已明确未补齐/未命题。实际浏览器刷新查看失败执行结果/顶栏，控制台检查和截图另附。运行中分支用已读取的真实RUNNING形状做定向回归；任务已失败，没有为了拍运行态截图重发模型，不把离线运行态组件测试称真实活跃浏览器验收。按用户要求未重复390px；完整出卷/90%/其他角色仍未验收。
