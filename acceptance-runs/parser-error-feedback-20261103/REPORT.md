# DEV-25 解析错误反馈修复

2026-11-03。用户会话 bef17f72-e5b6-551b-b199-3484159eba3f；失败任务 ebf08d8f-4b58-44a5-a746-81d06bfc4c6f。

## 原因与改变

真实运行先收到3次503和1次500，4次重试后没有有效结构正文，10分33秒结束为HERMES_OUTPUT_INVALID。DSH tracker未投影llm/retry；前端失败卡使用固定文案，不显示后端安全解释。同一失败又在用户执行摘要、助手文字和当前反馈中重复。

现新增严格白名单重试元数据，只包含次数、上限、HTTP状态和分类，不传供应商正文、模型正文、私有推理或凭据。精确task_ref/session_id绑定，反馈时间戳推动现有SSE更新。失败输出独立failure.summary/action，页面直接显示原因和恢复方式；保留折叠诊断。当前任务绑定的重复通用回复不再重复显示，历史存储消息不改写。余额不足、认证、限流、网络、上游5xx、截断、格式无效和未知原因分别处理。

仅为上述已失败任务从其自有重试事件补回feedback.upstream。repository自动更新job.updated_at；原终态和feedback.updated_at保留，不改耗时、原附件、内容或要求。未重新调用模型。diagnostic-restoration.json记录此操作。

## 验证

- backend.log：27 passed、24 subtests；callers.log：21 passed、2 subtests；frontend.log：11 passed；build.log成功；lines.log无超过200行文件；UI detector无发现。
- 扩展边界回归boundaries.log：22 passed、10 subtests，另1失败是未改动的语义版式编译测试期望profile v2而当前输出v3。未改断言换绿，未宣称全套通过。
- 当前真实页面点击“重新读取工作台状态”后发现用户已重新上传启动另一任务a7d64f2a-cba8-4860-8fd6-acb8dab05c4c；随后进入确认基本信息，未中断/重发该任务。
- 旧失败终态不再是当前页面活动任务，因此使用真实失败job的公开投影，在临时只读页面渲染同一个生产SubmissionFeedback组件。点击诊断展开、切换重试阶段，检查具体原因与恢复操作、旧通用回复去重；browser-failure.png、browser-retry.png为回放证据，不能冒称当前业务任务实时失败。
- 窄屏初次回放fixture保留了旧终态消息，已修正fixture；旧browser-retry-narrow.png不作为最终业务验收证据。未故意发送计费请求制造503。

不改变模型供应商和重试策略，不绕过输出校验、不重发UNKNOWN任务。此次只修复错误信息传递，不保证外部模型服务不再503。
