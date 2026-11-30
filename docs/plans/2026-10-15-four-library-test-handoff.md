# 知卷四库安装和逐库测试交接

更新于2026-10-15。主方案：[上传参考卷一键生成详细方案](2026-10-15-one-click-reference-exam-plan.md)。任务归属DEV-11，当前IN_PROGRESS，尚未完成一键保真成卷验收。

## 1 接手指令和授权

请接手本仓库的参考卷自动生成验证。**先核对并安装 PaddleOCR、Docling、Typst、MinerU 四项，然后按这个顺序一个一个测试。** 不允许只测试OCR识字；每项都要追到实际排版/内容替换/可编辑Word和PDF的能力边界，并记录实际文件。

用户最新要求优先于旧文档：

- 产品是懒人工具：上传Word或图片，加命题要求，系统自动处理；不让教师填写坐标、逐框用途、题区映射或手动锁定。
- 后续候选仅这四个。Java、Maven、docx4j已经按用户要求清理；**禁止重新安装**。docxtpl也不作为新增选型。PaddleOCR等必需运行依赖可安装，但需事先列出用途、位置、预估体积，并在完成后列出真实版本与大小。
- 用户明确允许持续测试所需计费调用，授权在这条链路内继续有效，不必反复确认；仍通过项目已有Hermes/记账/隔离路径，保存真实usage和费用。UNKNOWN/RECONCILING先对账，绝不重发旧run。
- 用户观察到后端约11 GB内存后手动kill，本次已重启；后续必须记录每个进程及进程树的内存，不能让测试拖垮后台。
- 不提交或推送Git、不清库、不公开发布、不修改无关项目。原始试卷保持不变，产物存新目录。

“把方案交给另一个agent”是人工交接；本轮未新建其他聊天，也未向其他聊天发送消息。

## 2 当前服务状态

仓库：`/Users/fangzengxing/zhijuan_spec_v1_4`。现有大量未提交/未跟踪改动，先核对Git状态及根AGENTS.md，不覆盖用户修改。

2026-10-15 22:13左右（Asia/Shanghai）的实际验证：

| 服务 | 当前结果 | PID | RSS采样 |
| --- | --- | ---: | ---: |
| API 8000 | /healthz=200，/readyz=200，generation.ready=true | 91736 | 103.1 MiB |
| 主Worker | 新心跳正常 | 91758 | 87.2 MiB |
| 主scheduler | 新心跳正常 | 91759 | 98.0 MiB |
| 前端3002 | 用户原会话查询200、版本v5 | 原有进程复用 | 未作专项统计 |

这只是重启后的空闲RSS采样，不是峰值、稳定性结论或内存问题修复证明；接手时重新查询PID，不复用历史PID执行kill。

- 数据库：`zhijuan_local`，PG、RabbitMQ和原有模型网关未重建。
- 重启前RabbitMQ generation队列 ready=0/unacknowledged=0，数据库待投递outbox=0。
- 重启前后generation_jobs状态计数未变：COMPLETED 25、FAILED 10、PARTIAL_FAILED 4、RECONCILING 2；历史未决任务保持原状。
- 正确工作台工作流字段在 `workbench_sessions.snapshot->'workflow'`；不要查询不存在的state列。
- 独立DEV08进程和8018服务保留，不能误停。
- 记录：`acceptance-runs/runtime-restart-20261015-handoff/before.json`、`after.json`、`report.md`。

安全重启入口：先读取 `docs/local-development.md`、运行 `.venv/bin/python tools/local_runtime.py doctor`，核对活动任务和队列；缺API时沿用 `tools/start-local.zsh --serve-api` 的launchctl托管，Worker/scheduler使用现有 `start-generation`。健康的现有服务不重复启动。禁止为绕过历史RECONCILING修改任务状态或账本。

## 3 实际原件

三年级Word来自用户会话 `10998559-aec7-54a2-81e1-a71858b63860`：

`uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx`

实际SHA256：`d3e3244fac7e176dd271c5ed00c840d4d7121a1cd293a6758f6cd3dc8298c5e6`。界面可能显示来源清单聚合hash，不应把两种hash混为一谈。

图片依次为仓库根目录：

1. `语文7年级试卷.jpg`，SHA256 `e6588cda4b6fa52772e7ae817aa5182e73f9b9d9bf16737122673ddeea70cf8b`。
2. `语文7年级试卷1.jpg`，SHA256 `7dcab7f4e7df0a0bcd3c692616b382d5bde1483a7f1ca9b8bbb94de287611229`。
3. `语文7年级试卷2.jpg`，SHA256 `e86dd359ea40de68d42db4b0a6de99fcf70defc3aa5b5c6d6b3859a58d7cc85c`。

这三图已与 `/tmp/reference-layout-input/` 旧副本比对字节一致；优先使用仓库原图路径，不依赖可能消失的tmp。

来源清单：`acceptance-runs/one-click-layout-poc-20261015/input-manifest.json`。原件含题目/答案，属于教师私有测试来源；不能把参考复原稿注册成学生新卷。

## 4 四库现状及安装要求

| 项目 | 本轮实际状态 | 接手第一步 |
| --- | --- | --- |
| PaddleOCR | 已装：paddleocr 3.7.0、paddlepaddle 3.3.1、paddlex 3.7.2；Python 3.12独立环境；12个模型 | 检查现有环境和模型，勿重复下载；先解决大图无输出与内存问题 |
| Docling | 未安装 | 独立venv安装所选稳定版，锁版本，最小导入/转换检查 |
| Typst | 未安装 | 优先下载官方预编译CLI，验证版本和最小PDF编译；不额外安装Rust工具链 |
| MinerU | 未安装 | 独立venv，依锁定版本官方说明装最小解析依赖；登记代码、模型许可和资源要求 |

保留环境：`.runtime/layout-poc/venv/`，约1.2 GB；Paddle模型：`/Users/fangzengxing/.paddlex/official_models/`，约1.0 GB。当前环境101个Python包是已安装文档解析依赖及Word导出所需python-docx；安装客户端包不表示已调用其云服务。

推荐新目录为 `.runtime/four-library-poc/docling/`、`mineru/`、`typst/`，彼此隔离，不能升级项目主`.venv`。安装所有库和最小冒烟完成后，再逐个运行真实样卷；不要同时加载四套模型。新增安装清单必须可回收，避免向系统目录或共享环境散装。

原安装记录 `installation-inventory.md` 是清理前历史；当前清理结果见 `acceptance-runs/one-click-layout-poc-20261015/cleanup.md` 和 `cleanup-manifest.json`。不要从旧安装清单推断Java仍存在。

## 5 已做试验和不可误用的结论

### Word原件事实与渲染

- 该三年级Word含8张图片、3个表格、2个分节；`w:ruby`数量为0。看拼音写词语的拼音/田字格在PNG中，正文另有普通文本拼音。
- 旧记录对该文件“原生ruby”的判断不适用于实际文件；不能把保留拼音PNG等同于拼音文字可编辑。
- 初次使用Codex自带LibreOffice时中文未显示、输出3页；原因是测试进程未配置中文字体搜索。加入现有字体配置后原件为5页。
- 保留的 `.runtime/layout-poc/fonts.conf` 指向系统已有中文字体并设置替代；未安装新字体。`fontcache/`属于本地渲染缓存。
- 文档渲染使用Codex bundled LibreOffice，不替换为系统桌面LibreOffice：`/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice`。
- Python渲染器：`/Users/fangzengxing/.codex/plugins/cache/openai-primary-runtime/documents/26.1013.11914/skills/documents/render_docx.py`；运行它用bundled Python 3.12，并设置FONTCONFIG_FILE指向上述配置、SAL_FONTPATH=/System/Library/Fonts/Supplemental。

### 已停止的Java路线只留历史证据

原Word经docx4j读写后，5页图像与同环境原件逐页像素一致，8张媒体字节一致；几处文字替换后仍为5页。表格固定行高导致转换裁字的试验改为最小行高后可读，但布局有局部移动。新增一处原生ruby的探针在PDF里出现重复拼音，未通过最终视觉检查。

上述仅是技术实验，不是整卷原创生成，也不是所有图片/拼音都可编辑。源码、JDK、Maven和库已删除，**不得恢复这条路线**。产物仍在 `acceptance-runs/one-click-layout-poc-20261015/`，用于了解历史失败，不能冒称当前交付。

### PaddleOCR尚未通过

- 3.7.0文档解析环境与官方模型安装成功。
- 默认HuggingFace源下载UVDoc卡住；改用该库官方支持的 `PADDLE_PDX_MODEL_SOURCE=bos` 后模型下载完成。
- 首轮CPU推理进程曾观察到约6.4 GiB RSS，大图推理长时间没有页面产物；该采样不能解释用户后来观察到的11 GB后端占用。
- 改为单线程及VECLIB/OMP/OPENBLAS线程数1后，模型约5.8秒加载完，但仍出现诊断栈定时输出；最新目录没有DOCX/PDF导出证据。日志的 `Timeout (0:02:00)!` 是faulthandler定时栈，不是业务成功、也不必然是引擎抛出的超时异常。
- 当前没有本轮Paddle测试进程运行。不要把“环境装好了”登记为OCR通过或版式通过。
- 保留脚本 `tools/reference_layout_poc/paddle_trial.py`。它目前一次装载多个模块，且没有硬内存/进程树超时保护；先补外层监控与分阶段诊断，再跑原图。
- 日志：`paddle-default.log`、`paddle-bos.log`、`paddle-single-thread.log`。费用记录：`usage-summary.json`；此前实际计费模型请求数为0，都是本地试验。

## 6 逐库测试执行表

先建立四项安装清单和版本冒烟，然后严格串行：

| 顺序 | 测试 | 必须交付的证据 |
| --- | --- | --- |
| 1 PaddleOCR | 三图方向/版面/表格/图形/文字；Word同源渲染页；真实导出并修改文本 | 原始输出、修改后的DOCX/PDF、逐页对照、图片/拼音完整性、耗时/内存与失败 |
| 2 Docling | 同一组原件；结构与来源关系；用现有Word链填入替换内容 | 结构保留差异、真实DOCX/PDF；明确哪些是库原生能力、哪些由知卷补充 |
| 3 Typst | 消费同原卷的结构和版式事实，生成替换内容的PDF，检查分页/图片/拼音 | Typst源与实际PDF；同内容的Word链产物对照。它不是OCR，也不原生输出DOCX，不得假称全链路单库完成 |
| 4 MinerU | 同一组原件，重点复杂布局、图形、拼音和表格 | 结构、通过现有Word链得到的实际DOCX/PDF、许可版本、资源测量与失败样例 |

每库要同时保留基线、内容替换后结果、可编辑性检查和视觉检查。可编辑性至少通过修改正文/表格/对应可编辑对象后保存并重读来证明，不能只检查扩展名是.docx。原图内拼音若仍为图片，明确记为“外观保留、内部文字不可编辑”。

可复用的既有题目不重新生成。需要真实原创命题时按已授权范围使用现有Hermes链，学生卷不得保留原答案。实际生成成功之前，不把模板复原样本称作新试卷。

## 7 内存控制与结束条件

- 本机24 GiB内存。一次只运行一个解析子进程；退出后核对进程树消失和内存回落，再启动下一项。
- 初始停止线：解析进程树RSS>6 GiB、可用内存<6 GiB、单页无进展>10分钟。接手需在监控包装中落实，不能把本说明当作已实现的OS限制。
- 不向长驻API/Worker加载多套模型；重型解析任务使用独立可终止子进程。API、Worker、scheduler单独采集空闲和测试中RSS。
- 超线不直接扩大限制强跑，先诊断阶段和批量；分辨率下降需要核对题干、拼音、细线等信息是否丢失。
- 每个库都有PASS/FAIL/REVIEW/本机资源不满足的结论及证据。失败应继续定位和有界修复，不使用无限重复相同命令。
- 最后给出四库对照与推荐组合，列明仍需知卷自建的模板编译/语义映射能力。未经真实文件检查不能称一键成卷完成。

## 8 交付记录

请在新acceptance-runs目录保存报告、版本/依赖清单、输入hash、脚本、Word/PDF、逐页截图、内存曲线、调用费用和失败记录；不要打包密钥、原始私有推理或未经授权的其他试卷。

按仓库Bug流程处理实际修复，填写DEV-11独立交接；账本变化后生成current.md，最后运行project_memory.py finish --task DEV-11。记录门禁PASS不等于业务验收。当前这份交接已经把四库安装与执行顺序写定，接手不需要再让用户重述或填写坐标。
