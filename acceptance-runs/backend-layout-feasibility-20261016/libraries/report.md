# 四库接入现有后端前的真实兼容验证

2026-10-16。**没有接入生产主链，没有证明网页上传即改善，也没有以独立样卷冒充网页成果。**本轮回答：哪些库的真实输入/输出适合后续接线，哪些信息会丢，以及必须保留哪些现有能力。仅新增`tools/reference_layout_integration/library_probe*.py`和显式公共测试fixture；未改services、source_bundle、worker、DB或触发计费。

## 同源输入及实际结果

输入hash按本轮实际字节动态计算，见`input-manifest.json`：用户授权三年级DOCX及三张七年级JPG。真实原Word全量包含学生和答案，145非空段、3表、8图；本轮是教师私有预处理验证，不能把原答案导入学生投影。

| 引擎/已装版本 | 实际调用 | 原生事实 | 兼容结论 |
| --- | --- | --- | --- |
| Docling2.139.0 | 实际原Word，native DOCX离线 | SUCCESS；118items、2表、8图；8图解码像素均匹配原件；无物理页/源XML段号 | 可辅助文本/图/部分表结构，不能替换原Word锚点与全部表对象 |
| MinerU4.0.12 | 实际原Word，Flash、image_analysis=false、本地SDK | 110blocks、3表、8图；全部8图像素匹配；HTML保留rowspan/colspan | 对现有合并表提取缺口最有直接补充价值，但仍需要源锚点适配 |
| PaddleOCR3.7.0/Paddle3.3.1 | 计划原JPG第一张，默认guard实际拒绝启动 | available6,283,935,744B低于6GiB；NOT_STARTED，子解析未运行 | **RESOURCE_BLOCKED，不得称能接或识别通过**；其余两图未继续 |
| Typst0.15.1 | `generated_content`从candidate.public测试载荷产出的真实当前renderer对象→实际PDF | 1页1190.55×841.9pt；同原Word纸型边距两栏参数；公开测试文字可提取 | 可接公共内容PDF渲染分支；不是解析器，不出DOCX，不替代同源Word转换 |

Docling/MinerU正文及表格的规范化串联文本均包含源145段的内容，**这只是未发现文本遗漏的辅助事实，不是完整接入/顺序/正确性PASS**。可唯一匹配回原source_docx的`xml-pN`分别仅103/97段；重复文本、表内段聚合和拆分必须保持不确定，不按新序号冒充原ID。唯一文本锚定子集未发现顺序反转，未覆盖全部段/题组顺序，不能代表阅读顺序验收。

## 真实不兼容及丢失

**Docling表退化**：原三表为11行合并评价表、4×2计划表、1×1多段答题框。原生仅返回前两表（11×4逻辑网格、4×2），最后1×1表变成普通文字，原内容未丢但**表格/答题框对象丢失**。前两表按单元格文本集合唯一对应源t1/t2，原生table_data保留合并元数据；不能再用纯rows二维矩阵抹去这些合并信息。原生日志还报告3条`VML image cannot be found`警告；8个实际DrawingML引用图均保留，不能据此声称所有VML/装订图形已保真。

**MinerU页信息不是物理分页**：原生导出2个逻辑page，原件元数据declared page_count为3且陈旧；已知同源LibreOffice PDF实际5页（学生3+答案2）。两者都不能填入source_bundle.pages的真实page。原生每个block未保留原OOXML `xml-pN`/rId，也未提供可直接用的Word浮动锚点、分节分栏、边距、固定行高/边框。原生3表按文本集合唯一映射源t1/t2/t3，保留HTML合并结构；这比Docling保留答题框更完整，但**仍不能直接拿来覆盖source_docx有序原始结构**。

两库此次只是保留8张栅格图片；没有证明图内拼音/漫画文字被识别、可编辑或理解，更没有自动确定各图题目归属。两库8图都含2张答案图，说明预处理忠实保留教师原件；学生输出必须由现有私有/公开分离流程决定用途和剔除答案，不能因库成功解析就把全量资产投影到学生。

## 对应现有模块的最小适配（尚未接线）

- `services/template_documents/source_bundle.py`：维持现有原件保存/sha绑定与页预览，将辅助库结果作为版本化私有结构观察，不替换已有segments，不把native SUCCESS传成bundle.complete。最终来源资产必须由受信file_store实际保存，当前probe-asset是明确占位，不是可用storage_key。
- `source_docx.py`：继续以原XML段序、`f1-<sha10>-xml-pN`、rId/媒体关系为权威。只对唯一文本或图像像素匹配生成**候选**映射；重复/无法定位的源ID、page、bbox保持空并给REVIEW。禁止以库item序号回填原段号。
- `source_tables.py`：当前只支持矩形未合并表，本原件t1有14个合并标记而被排除cell metadata，t2/t3可支持。MinerU保留三表及合并HTML，是可先评估的辅助抽取；需新版本cell span合同或原XML几何旁路，不能把跨行跨列flatten成普通rows。Docling t3退化时应保留原OOXML表并报告差异，而非悄悄算2表成功。
- `source_conversion.py`：**保留**现有隔离LibreOffice同源Word→PDF。两库原生DOCX没有可靠物理分页，Typst重新排公共文字也不是同源转换。
- `services/reference_layout/extract.py`/`assemble.py`：继续使用原XML分节/纸张/列事实与受信PDF页定位。库items可补充块层级/表span/资产，但必须带原件sha、引擎版本、真实来源native_id；物理页与bbox在没有可靠对齐前必须为空。不能绕过当前锁定/检查规则自动发布。
- `reference_layout_renderer.py`：Typst可作为另一个公共PDF后端，消费当前questions/fields/materials；当前文本flatten合同丢失结构化数学/图表，新增桥接必须明确支持或失败。缺失question-region绑定/源锚点时不能宣称保原版式；保真DOCX仍需原包路径，不应让Typst PDF替代Word可编辑交付。

## 资源、隔离及停止条件

默认6GiB解析门槛首次阻止Docling，证据保留`docling-guard/result.json`。主代理随后明确批准**仅原生XML DOCX轻配置**：树RSS1GiB、available4GiB、无进展90秒；这不改`resource_guard`默认值，不适用于图片/VLM/Paddle。`native-light-scope.md`记录批准范围及先前失败。

两库串行、HF/Transformers离线、MinerU独立config禁用LLM/图片模型；macOS `sandbox-exec (deny network*)`实际限制网络，防云上传/权重下载。Docling有效调用4.03秒，1秒采样树RSS最大403,668,992B（385MiB）；MinerU约1.02秒、采样最大18,989,056B（短命进程的离散采样不是绝对峰值）。全部guard记录release.verified=true，未留下解析进程。首轻量Docling启动因runner误resolve venv软链接而选错基础解释器失败，保留日志，修正为保留venv绝对路径后唯一真实解析成功；没有靠改资源限额换绿。

Typst补充在相同轻量1GiB/4GiB、60秒限制与网络deny下真实编译，约1.02秒、采样18,776,064B，release verified。实际PDF和公开内容来源见typst目录。公开对象为明确合成测试输入，**不是真实模型生成题、不读取acceptance人工样卷**。

Paddle按原6GiB/6GiB/600秒在真实当前内存检查时NOT_STARTED，按要求不重复。Docling图片与MinerU扫描/VLM没有本轮模型准备授权，三张JPG仅完成来源hash绑定，未上传/未推理；逐项状态见`scan-boundaries.json`。**图片输入接入仍未证实**，不能把原生DOCX成功推断为照片可用。

停止条件：触资源线立即停止；无模型/外部请求/资产逃逸/原件sha改变即拒绝；缺图、表类型退化、来源不唯一、分页不可信均保留显式REVIEW/失败，不能将源fallback插入后冒称库原生保留。后续是否真正接到网页必须另行通过上传→后端记录真实引擎→来源资产→公开输出的端到端验证，本报告不冒称已完成。

## 证据与检查

每库native.json/native.md、真实导出assets与observed-items、mapping/source-contract及contract-mapping保留；各guard result/samples/parser.log保存实际返回码/时间/资源/释放。3项有限映射回归通过（重复来源不猜ID、缺图不回填、文字覆盖不伪造物理页），见`probe-checks.log`。所有新增自有文件少于200行。
