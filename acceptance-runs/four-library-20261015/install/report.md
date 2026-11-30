# 四库隔离安装与最小冒烟

执行日期：2026-10-15至2026-10-16（Asia/Shanghai）。归属DEV-11安装子任务。结论：四项软件安装、版本、轻量冒烟PASS；不代表真实参考卷、一键原创成卷、90%格式或扫描模型就绪。新版优先级下，软件安装不作为OOXML直接成卷阻塞。

## 实际版本与位置

以下路径均相对仓库`/Users/fangzengxing/zhijuan_spec_v1_4/`，Python均3.12.14。主`.venv`未安装或升级依赖。

| 项目 | 实际版本 | 路径 | 实际磁盘占用 |
| --- | --- | --- | --- |
| PaddleOCR / PaddlePaddle / PaddleX | 3.7.0 / 3.3.1 / 3.7.2 | `.runtime/layout-poc/venv/bin/python` | 复用既有1.2GB环境，原模型约1GB |
| Docling | 2.139.0（torch2.14.1） | `.runtime/four-library-poc/docling/venv/bin/python` | 1.4GB |
| Typst | 0.15.1 (9dfd3a08) | `.runtime/four-library-poc/typst/typst-aarch64-apple-darwin/typst` | 57MB，含14.44MB官方压缩包 |
| MinerU | 4.0.12（torch2.14.1、ONNX Runtime1.31.0） | `.runtime/four-library-poc/mineru/venv/bin/python`、同目录`mineru-kit` | 1.5GB |
| 可回收wheel缓存 | 版本固定的官方依赖 | `.runtime/four-library-poc/wheels` | 424MB |

精确allocated KiB在`installed-sizes.json`；三个Python环境完整版本锁在`*-requirements.lock`。Typst官方资产SHA256匹配，见`typst-verified.json`。现有系统中文字体复用，未另装字体或Rust/Java/Maven/docx4j/docxtpl。

## 本轮通过的实际检查

- Paddle：三个模块真实导入及版本读取PASS，未构造推理管线，未重复下载现有模型。`paddle-import-smoke.log`及result记录。
- Docling：`DocumentConverter`和torch真实导入PASS；`pip check`无依赖冲突。新建合成`minimal.docx`，包含中文标题、正文和2×2表格，限定DOCX格式、HF离线环境；转换状态SUCCESS，JSON与Markdown中有原文本/表格。见`docling-native.json/.md`及native-smoke日志。它是原生读取和结构输出，**不是原DOCX保真回写**。
- Typst：版本PASS；`minimal.typ`中文、表格、公式编译出实际`minimal.pdf`；用项目现有pypdf核对1页及可提取中文/表格文字，见`typst-pdf-check.json`。这是合成小文件，不是参考卷视觉验收，不原生导出DOCX。
- MinerU：完整依赖从本地已下载wheelhouse离线安装，`pip check`无冲突；版本CLI及`models show`PASS。合成`minimal.docx`经`mineru-kit parse ... --tier flash --disable-image-analysis`输出实际`mineru-native.md`，中文及表格断言PASS、1页、日志原生解析约3.65秒。CLI启动至结束guard记录6.04秒。未加载扫描模型、未配置远程API。

## MinerU4本地运行边界

使用独立配置，不读取共享`~/.mineru`：

```bash
export MINERU_HOME=/Users/fangzengxing/zhijuan_spec_v1_4/.runtime/four-library-poc/mineru/home
export MINERU_CONFIG="$MINERU_HOME/config.yaml"
.runtime/four-library-poc/mineru/venv/bin/mineru-kit models show
.runtime/four-library-poc/mineru/venv/bin/mineru-kit parse input.docx -o output.md --tier flash --disable-image-analysis
```

配置明确`small_backend: onnx`、`vlm.engine: llama-cpp`，LLM辅助标题分级/跨页表合并均false。官方4.x安装/接口已改变，不使用旧`pipeline`extra。`parse`默认本地，未传`--remote`或`--remote-url`；本次原生DOCX解析不需要token。官方代码参考存`mineru-*-reference.txt`，实际安装包及CLI为本轮验据。

`models show`实际报告四组权重全部缺失；ONNX小模型和GGUF VLM还没有下载。软件安装及原生DOCX能力PASS不等于扫描页解析可直接运行。新权重许可、下载大小、内存需按后续选择单独核对，不能据代码许可推断。无需为了当前OOXML成卷目标先下载全部模型。

## 资源与失败证据

初查macOS27 arm64、磁盘空闲558GiB。首次Docling pip在metadata阶段遭遇系统available约5.8–5.9GiB，按初始理解停止；只停止本安装子进程，见`resource-samples.jsonl`和首次日志。主代理随后明确6GiB线针对正式推理，低资源安装改用树RSS1GiB/available4GiB/无日志600秒停止线；正式推理6GiB/6GiB线没有放宽。成功重试1122.11秒，网络wheel下载为主要耗时。没有伪称首次尝试通过。

Typst urllib首下载遇TLS EOF，保留失败日志；curl有界重试成功，未禁用TLS，官方digest验证成功。临时轮子只在完整且ZIP目录可读后缓存；Torch额外比对PyPI2.14.1官方SHA256，避免MinerU重复下载127MB。

每2秒采集进程树RSS和available，`*.resources.jsonl`与`resource-summary.json`保存。下列是**离散采样最大值，不能当绝对峰值**：安装Docling277.8MiB/MinerU359.5MiB；导入Docling304.8MiB/Paddle207.0MiB；原生合成DOCX读取Docling240.9MiB/MinerU105.8MiB。短命进程可能在采样间退出，`models show`的零采样不代表零内存。成功阶段未触guard，最低available约6.02GiB。安装与轻冒烟进程均已退出；未启动额外长驻API/Worker。

## 未做及交接

未测试真实样卷、页面、下载导航、教师内容、学生答案隔离、真实PDF视觉保真及Word编辑性；未发生生产计费模型请求、云端上传样卷、发布、迁移、清库、Git提交/推送。安装报告不宣称任务完成或APP-E2E通过。许可范围和尚未核对的权重见`license-scope.md`。账本、finish与整体DEV-11交接由主代理维护，本子任务未改账本。
