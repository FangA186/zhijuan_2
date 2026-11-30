# 四库隔离安装前清单

2026-10-15；DEV-11安装子任务，仅本地最小冒烟，不代表真实样卷验收。

修改前核对Git状态：仓库有大量用户及并行工作修改，仅写本子任务目录。系统为macOS 27.0 arm64，磁盘可用558 GiB。项目主`.venv`保持原状。

| 依赖 | 用途 | 安装位置 | 新增体积估算（不含模型） |
| --- | --- | --- | --- |
| PaddleOCR 3.7.0 / Paddle3.3.1 / PaddleX3.7.2 | 复用OCR及文档结构依赖 | `.runtime/layout-poc/venv`，已1.2GB | 0；已有模型约1GB，不重复下载 |
| Docling 2.139.0 及其默认Python依赖 | 文档结构转换、PDF/图片识别运行基础 | `.runtime/four-library-poc/docling/venv` | 1–3GB；pip缓存另0.5–1.5GB，禁用pip缓存 |
| MinerU 4.0.12及默认Python依赖 | 最小文档解析；具体本地后端按版本官方依赖再核对 | `.runtime/four-library-poc/mineru/venv` | 最小包0.3–1GB；macOS arm64默认安装Torch后端，可能另1–3GB；不安装CUDA或服务器推理栈 |
| Typst 0.15.1官方arm64预编译 | 本地生成PDF | `.runtime/four-library-poc/typst` | 14.44MB下载，展开约40–70MB；不装Rust |

安装顺序串行，pip不加载推理模型；每步版本/导入冒烟后退出，不同时加载多个重型模型。实际样卷由主代理统一协调。进程树RSS上限6GiB、可用内存下限6GiB、10分钟无进展停止。没有生产API计费、清库、发布、提交或推送。

## 官方来源（本次联网核实）

- https://docling-project.github.io/docling/getting_started/installation/ 默认`pip install docling`，macOS arm64受支持；模型许可单列。
- https://opendatalab.github.io/MinerU/quick_start/ 当前4.x主版本；默认最小安装不等同本地后端完整就绪。
- https://opendatalab.github.io/MinerU/quick_start/extension_modules/ 当前4.x使用`torch`等extras，旧`pipeline` extra已移除。
- https://github.com/typst/typst/releases/tag/v0.15.1 官方预编译。
- PyPI及GitHub官方实时元数据保存在`official-metadata.json`，版本锁定以上实际读数，不依赖搜索摘要缓存。

## 实际停止事件

Docling首次pip安装在依赖metadata解析阶段停止。连续两次`psutil.virtual_memory().available`为6,251,479,040及6,373,900,288字节，均小于6GiB（6,442,450,944字节）；安装进程树仅约155–156MiB，因此不能归因为本次解析模型失控。严格遵循停止线终止本安装子进程，未停止其他应用或长驻服务。保留首次日志，恢复前不运行重型冒烟。资源采样见`resource-samples.jsonl`。Pip尚未进入正式包安装，不能声明Docling已经安装成功。

MinerU4官方当前默认本地引擎：macOS本地VLM为llama.cpp，小模型auto可选MPS/Torch或ONNX/CPU。可选LLM后处理默认关闭；本次将指定新建独立MINERU_HOME与配置，禁用该后处理，不使用现有用户配置/API key。首轮不下载权重。许可证归档文件分别保存；尚未下载的模型权重许可只能登记待核实，不能据代码MIT/Apache推断。

主代理澄清停止线范围：6GiB available是正式解析推理门槛；低资源串行pip安装可在安装树RSS<1GiB、available>=4GiB下继续，不加载模型。首次停止证据仍保留；恢复使用install_guard.py，采集2秒间隔资源并落实安装专用1GiB/4GiB/10分钟无日志进展门槛。该安装门槛不用于正式推理，正式推理仍维持6GiB/6GiB。

为避免MinerU隔离环境再次下载同一127.3MB官方Torch轮子，在`.runtime/four-library-poc/wheels/`保留本安装临时目录中已完整下载的torch2.14.1 arm64 wheel，并比对PyPI该版本SHA256；只复用完整且校验匹配的官方包。额外磁盘约128MB。该缓存可回收、不共享site-packages、不影响隔离性，未添加其他候选库。

经主代理协调，允许Docling网络等待期间并行下载/解包轻量Typst预编译包；这不是模型并行推理。下载进程同样受安装guard约束。为减少后续重复下载，可额外保留当前pip已完整下载并能完整读取ZIP目录的官方依赖wheels快照（总缓存预估不超过500MB），记录SHA256及来源，仍分别安装进独立venv。

为了利用主代理授权的轻量并行下载/解包窗口，Docling最后大wheel下载时仅准备MinerU独立venv及`pip download`依赖；本地复用wheelhouse，不加载模型。真正安装MinerU在下载集完整、Docling安装结束后执行；两条轻下载各有guard且实际树RSS总和远低于1GiB。
