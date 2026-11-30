# 本地模型下载约束（推理前登记）

PaddleOCR：优先复用现有 `/Users/fangzengxing/.paddlex/official_models/` 约1GiB、12模型；不得重复全量下载。源码确认PP-StructureV3通过WordMixin原生save_to_word输出DOCX。首次受资源/时间保护停止后最多一次禁用UVDoc文档展平的定向诊断，原始像素/文字内容不主动降采样；该配置差异必须记入结果。

Docling：模型缓存定位仓库 `.runtime/four-library-poc/docling/cache/`，HF_HOME固定其下huggingface；文档版面/表结构权重估计1–2GiB，OCR权重估计0.1–0.3GiB，实际包/模型会在安装后按锁定版本源码核对，精确文件及大小下载后登记。用途仅本地布局/OCR/表格解析；不调用云模型服务。Word原件先走原生DOCX后端，避免仅为原生文本启动OCR模型。

Typst：无OCR模型。复用系统Songti SC等中文字体；不安装额外字体或Rust工具链。只消费真实解析出的结构/图片，无法获得解析内容的来源明确NOT_RUN，禁止填入人工伪造解析结果。

MinerU：4.0.12本地Flash/Standard配置；隔离MINERU_HOME与缓存，外部LLM disabled。Flash原生Office解析不应加载重VLM；Standard所需本地ONNX版面/识别模型，待锁定安装源码核对后补充准确用途和预估体积再下载。若Standard实际需要GPU/不可安装的本地依赖或超过资源线，记录环境阻塞，不能启用远端服务绕过。

下载只连接公开模型仓库获取权重，不上传原卷。不得因为下载/解析失败自动启用远端OCR、远端LLM或第三方在线Demo。本轮模型计费调用禁止。
