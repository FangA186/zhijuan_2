# DEV-08 Astra 独立验收检查点（三）

执行者：GPT-6-Astra；2026-10-01。环境仍为隔离 API 8018、Vite 3002、PostgreSQL `zhijuan_dev08_acceptance_20260930`。本报告保留初轮及第二轮报告，不替代最终验收。**完整应用未通过，application_verified=false。**

此前已验证的 29 项 API 检查、目录/地区门禁、两轮真实搜索和取消、基础生成边界见 `report-r2.md`。下列是其后的独立证据。

| 范围 | 结果与证据 |
| --- | --- |
| HTTP PNG 与确认门禁 | `preview-rendering-astra-r3.json`、`chrome-preview-failure-gate-r3.json`：缺字体负例明确 503，嵌字正常例非空 PNG；Chrome 真实勾选后仍不能确认失败预览。未触及先前被安全策略拒绝的 blob。 |
| 模板恢复与修改结构 | 从当前确认快照恢复真实大题、总分与时长；教师诗文和作文要求保留。Chrome 经第二步明确修改分值、重新确认 v3，再恢复原值重新确认 v4，刷新读取对应版本。第三步只读逐题分值。见 `ui-structure-confirm-v3.json`、`ui-structure-confirm-v4-and-spec.json`、`chrome-template-v4-restored.txt`。 |
| 原创性 | `originality-astra-r6.json` 九项 PASS：现代设问复制 FAIL、高相似 REVIEW、合法短/长/跨块诗文引用 REVIEW，父材料与子题语境分开。保留 r3/r5 及长引文初轮 FAIL，不以离线结果宣称模型命题质量。 |
| 有序两图 | 原生 OCR 初轮中文乱码失败留存。`multi-image-native-ocr-r3.json` 与 `multi-image-api-r3.json` 修后 PASS：两张新合成图片顺序、哈希、中文识别和结构正确；Chrome 实际切换并查看两页图片。Chrome 原生文件选择因扩展权限未执行；上传由明确授权的 API 完成，不能称浏览器文件上传通过。 |
| UI 保存与规划准入 | `ui-live-planning-admission-r2.json`：浏览器实际 PUT 仅发送五个模板引用字段，保留两大题及逐题分值；POST 规划返回 202。保留先前 409 与错误拆分失败证据。 |
| 规划允许集合 | `planning-input-allowed-topics-astra-r2.json` 五项 PASS：模型输入显示与服务端绑定校验相同的篇目/作文标识；合成设计用可见标识可绑定，将篇目改回参考《劝学》仍拒绝。零模型调用。 |
| 明确部分/付费预览 | `explicit-preview-restriction-astra-r2.json` 两项 PASS：部分展示、剩余付费原件无法作为完整模板；普通“预览但展示全卷”对照正常。实际 API 上传，确认服务在隔离 repository 测试，未改当前指针。 |

第三轮真实搜索完成了 2 次搜索和 7 次网页读取，下载两份真实 PDF，最终未产生候选。原 Hermes 正常结束但自然语言结尾不满足当时 JSON 适配合同，任务为 FAILED；不能称完整候选搜索通过。原件复核确认：第一份是九页题目加两页答案，原 parser 漏识别“七、语言表达”，把答案页题号并入作文；第二份本身是“语文参考答案”专册。第一份来源地区未知且分值未给出，不能据标题或人工确认标为上海真卷。缺少显式页数不等于实际缺页。

当前 parser 对第一份重解析已经识别八个大题，作文只含第 23 题，答案边界正确；仍报告缺分值，未将原历史记录或搜索候选改写。见 `search3-source-reparse-astra-r2.json`。该报告保留一项 FAIL：学科前缀答案专册没有被识别为答案起始边界。随后用全新合成 DOCX 实证：标题“上海市高一语文参考答案”，仅答案解释和一题两分结构，API 返回 `complete=true`、无待核对项，隔离确认服务允许。`answer-only-prefix-source-initial.json` 是待修产品失败，已报主代理和后端；当前指针未改变。

两个实际准入规划均未形成可用蓝图：

1. 预算记录 827 的容器缺少 planner schema，异常发生在发起网络请求之前。独立恢复旧 Git 源码哈希并执行无网络容器诊断后，分类为 NOT_DISPATCHED。主代理据此保留审计并将该业务任务结为 FAILED；调用计数不清零、旧三条 UNKNOWN 不动。见 `planning-pre-dispatch-independent-r2.json` 和 `planning-reconciled-astra-readback.json`。
2. 预算记录 828 已实际发出，原生运行失败且无输出，原代理丢失具体 HTTP 状态。相同旧合同的独立合成协议诊断返回 400；旧 `difficulty` 只有 enum 没有类型。独立源码与合同哈希一致、实际 native SQLite 终态、零自动重试和无 pending outbox 支持仅业务任务结为 FAILED，费用仍 UNKNOWN。`planning-828-independent-decision.json` 记录该区分；`planning-828-reconciled-readback.json` 确认 828 保持 UNKNOWN/+1 占额/HTTP 与 usage 均 null，旧 578/581/719 仍保留。诊断请求 ID 和用量没有移植到原调用。

Chrome 对 828 的实际刷新只发生 GET；同任务仍显示 RECONCILING 时规划和命题按钮都禁用。390px 实际展开/收起摘要并滚动查看原因。见 `chrome-planning-828-refresh.json` 及对应桌面/窄屏截图。该轮未产生新控制台异常，原 BUG023 的历史错误单独保留。轻量文案缺口已报主代理：合法中文空 topics 且诗文/作文已配置时，摘要仍把“尚未添加考查章节”列为待办。

最终未覆盖：真实规划成功并确认、author/solver/reviewer 全链路、现代文原创材料实际输出、学生公共产物及工作台编辑/预览/打印、真实完整地区候选与同省差异确认、真实计划变更后准入失效、英语词表/语篇生产集成、最终稳定源码快照。英语旧链路缺口已用 `english-constraint-trace-initial.json` 独立证明，修复正在集成。Firecrawl 无服务，不能标真实备用工具通过。真实题目教学质量仍需 REVIEW。

后续英语独立检查：`english-real-ocr-astra-r2.json` 十一项 PASS，使用实际可见教材 `1dd3661a-77ff-49cc-acff-bc608fcdd9cf` 的第 73 页登记词表，本机原生 OCR 识别 206 词元，未 mock OCR。内存 Store 证明客户端伪造 snapshot 被重建、空 topics 必须附受信约束、词表与语篇要求进入 planner/author/reviewer 输入、主题变更增加 revision 并使旧 plan 失效、外部图片 URL 覆盖被拒绝；词汇教学适配检查仍为 REVIEW。只保留词数、原件/OCR 哈希和结构证据，没有保存整页词表文本。此项是实际 OCR 与服务变换验证，仍不代表 live API 保存、英语页面操作或真实英语模型输出通过；中文 live 规格回读仍是 revision 6。
