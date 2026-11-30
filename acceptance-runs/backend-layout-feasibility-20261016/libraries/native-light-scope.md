# 限定原生DOCX轻量验证资源分类

主代理本轮明确批准：仅原生DOCX XML路径，禁用图片分析、模型与云端；Docling/MinerU串行各一次。资源配置为进程树RSS<=1GiB、系统available>=4GiB、无明确进展90秒。依据先前合成原生DOCX实际采样约241/106MiB。本次仍必须真实原件运行与测量，旧数据不能代替新证据。

此前Docling默认6GiB门槛被阻止的精确证据保存在`docling-guard/result.json`；不是解析成功。扫描Paddle的6GiB/6GiB/600秒默认保护不改，`paddle-guard/result.json`已NOT_STARTED/RESOURCE_BLOCKED，按要求不再重试。此资源分类只用于禁用模型的原生XML流程，不用于扫描、VLM或生产主链。

新子进程使用HF/Transformers离线环境，MinerU独立本地配置并关闭LLM辅助；macOS sandbox-exec拒绝网络，阻止私卷上传与新权重下载。不引入模型、不读acceptance人工题、不写DB。结果保存原生数据及缺失项，不能靠原XML回填缺失后冒称库支持。

Typst本轮直接低资源CLI渲染，subprocess超时60秒、1个编译进程、无任何包import/网络引用；实测已产生PDF。它不是扫描/推理，不使用Paddle限额分类；纸张和两栏从实际源DOCX读出，公开内容由现有generated_content函数从显式candidate.public测试载荷生成。该测试不代表真实命题、原件同源渲染或DOCX输出。后续补采其RSS/available不能冒充此前未采样的峰值。

原生Docling轻配置首启动未导入成功：runner误将venv/python的symlink resolve为基础解释器，导致ModuleNotFoundError；未调用解析。已改为保留venv可执行绝对路径，一次启动修正后继续，首失败日志保留，资源线未改。
