# DEV-11 上游记录与响应流故障诊断

日期：2026-10-20。用户提供To-Tokens使用记录截图：当时仅一条gpt-6.1-sol、719输入/25输出的小诊断。用户要求先查模型，停止反复页面测试。

## 能确认的历史事实

- 17:19大语义任务f35c77ff-752f-434f-be3a-5b18ecdf3e75 / run_ddb0628c2f764f15bd001db6faa7efd6：预算1025在17:19:14.703预留，17:19:54.205记UNKNOWN，约39.5秒；6图、model6.1、DISPATCH_INTENT。HTTP状态、Content-Type、provider ID和usage没有保留。旧日志只有responses_stream_unknown / ValueError。
- 旧代码prepare/预留后才会进入此异常日志。最直接ValueError点是SSE帧JSON/UTF8解码错误，但无堆栈/帧/阶段标记，不能认定此次就是该点。固定SDK缺terminal报错与预算代码路径支持“HTTP响应曾打开”的推断，不能证明模型接受或完成。
- parser8645与小诊断author8644使用同一budget8650、外部drc.totokens.cc/responses、相同内部令牌及唯一外部密钥；比较只输出相等，不输出密钥或摘要。无容器HTTP代理环境差异。
- 当前源重建大run body239513B、6图原始95124B/base64 126840B，schema3737B，未触及已知本地限制；实际历史provider wire body未保存，不把重建大小冒充历史精确值。详见request-size-audit.json。
- 17:22微型run_6ffd53d8993f4a9a997f482fff52d650成功，预算1026实际719+25=744tokens，与用户截图相符。
- 在更早一次任务6dead88a中，本地strict_schema导入失败发生在reserve/网络前，无法进入模型调用步骤。该历史业务已按正常受限路径FAILED，费用仍独立pending_unknown，未补造回执。

## 补齐诊断后的独立实验

新增安全HTTP阶段、实际状态/MIME、实际prepared_bytes、独立x-request-id/cf-ray及有限错误code/param分类，不记录提示词、图片、正文、推理、凭据或任意错误消息。非SSE最多读取8193bytes后程序分类。70项离线通过、独立29项审查通过后，仅预算容器保留配置和挂载部署，无页面操作。

1. **相同schema、无图、小输入**：新run_dc4b989279714026a4889681551eb91e，预算1027。实际7499B，HTTP200、text/event-stream、真实response.completed和1339+146=1485tokens；本地新增事件白名单却因一条unknown事件标INVALID_OUTPUT，导致Hermes失败。
2. **发现并修复排查期间引入的兼容错误**：把“不允许原样下传”错误等同于“全流非法”。锁定SDK2.24.0包含旧白名单未列的reasoning_text.delta/done、queued、annotation等合法事件；具体1027是哪条未保留，不能反推。改为所有reasoning与未知非error事件整帧安全丢弃，仅计数，不采信其输出/usage/ID，不阻断合法完成。坏JSON、明确error、畸形/重复terminal仍失败。76项离线通过，独立策略审查认可；没有改1027历史记录或重发该run。
3. **6张合成图、相近请求大小**：新run_e0102db2682844799dbce8285749aa66，预算1028，6张确定性64×64合成PNG及140000B空白padding，没有原试卷内容。实际provider请求248356B，HTTP200、text/event-stream，完整completed、partial=false，诊断JSON符合严格schema并等于预期；2792+172=**2964tokens**。忽略1条response_extension事件，其内容没有下传。该实验与旧f35完全不同，不是旧run重放或真实成卷。

实验脚本semantic_probe.py默认只GET既有run，创建必须显式--create且文件不存在；新图像变体独立文件/task_ref/Idempotency-Key。最初诊断脚本漏Bearer被本地401拒绝，未产生run；该失败保留为semantic-schema-only-admission401.json，修正后另用新键创建，无未知重发。

## 结论与边界

已证实并修复一处本地事件兼容错误；当前模型、严格schema、六图和约248KB的独立调用链完整通过。不能以“只有小测试的使用记录”认定大请求没有发送，也不能把本地RESERVED或run admission当上游模型接收成功。

**原17:19 f35的具体响应内容已丢失，原因未完全查明。** 它可能未形成计量记录或在上游处理阶段失败，但无证据指定某一种，也不能认定零费。原1025保持UNKNOWN/usage null，不按后续实验回填，不重发原run。本地兼容错误是此次新探针独立重现的问题，不冒充旧f35的确定根因。

本轮未继续页面测试、未重绑或改动真实试卷、未生成答案。semantic_profile v2仍未真实采纳，学生卷和90%视觉验收仍未完成。

## 直接证据

- semantic-schema-only.json、semantic-schema-only-receipt.json、semantic-schema-only-transport.json。
- semantic-six-synthetic-images.json、semantic-six-synthetic-images-receipt.json、semantic-six-synthetic-images-transport.json。
- ../dev11-development-continuation-20261020/request-size-audit.json及new-calls-budget.json。
- ../dev11-http-diagnostics-20261020/report.md、../dev11-sse-extensions-20261020/report.md。
