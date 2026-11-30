# DEV-041 对话文件引用与真实分析状态

用户批准：2026-10-21保留发送后原位@文件交互、文件预览/下载、分析执行左侧、去可见角色标签，并显示真实进度/解释长时间不动。

原文渲染以本条message.file_references绑定真实asset ID，兼容mention_name原名和normalized name，React转义；同名多ID歧义不猜选。只从本会话READY original注册文件取预览下载URL，不从消息文本造地址。已内联的引用不重复下挂大卡，未提及附件保留行内入口；用户/处理状态按左右独立呈现，无“你/知卷助手/引擎”可见标签。

分析卡基于可信task kind/message_id/status/stage/time及白名单feedback：排队耗时从created算，处理从started算，页数与收到结果字数只取真实数值；阶段列表不造百分比。排队不冒充AI分析、进入parsing但未收到文本也不保证供应商接收；未知结果显示待核对，不变成失败重试。SSE断线继续每5秒只读GET，终态/切会话清理，迟到结果不切回旧会话，不触发POST。

当次后台worker/scheduler未注册，原outbox未投递；恢复既有服务让原job正常投递，不新建任务或重放旧run。服务为何被注销无充分证据，不宣称已永久修复所有停机场景。

排队后按created缩短为单call期限会把新阶段压到过去；现单次预算按真实started计算，并min原入worker期限，上限/次数不增，semantic重绑规则不改。精确受信本地DEADLINE_EXPIRED_BEFORE_ADMISSION与无输出/usage/providerIDs的结果保留明确失败；网络/准入不明仍待核对，不依据费用账本缺行宣称0费用。

旧任务的原错误已被历史映射泛化为UNKNOWN，未持久原始拒绝代码。d713由独立复核受信本地时序及部署guard后，精确绑定job v7/session v2/source/outbox107做一次事务CAS业务FAILED校正，审计标inferred_from_trusted_control_flow、original_code_recovered=false/cost_known=false；原错误/deadline/usageunknown和其他4未知快照不变，无新outbox或重发。特定运维helper无API/自动调用，不推广为通用UNKNOWN转失败规则；无充分证据仍保留核对。历史消息仍PENDING但task已FAILED时左侧显示静态停止原因，不旋转或继续累计耗时。无SQL迁移/新框架/新权限，模型仍当前批准Hermes+GPT6.1；消息/进度不公开模型私有推理、原始SSE或内部异常。

证据：acceptance-runs/dev12-chat-ui-progress-20261021；本任务登记DEV-13。完整出卷与90%排版仍独立验收。
