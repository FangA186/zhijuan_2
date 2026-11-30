# DEV-040 Word 矢量预览与结构解析能力边界

状态：用户批准修复 BUG-20261021-001；DEV-12。原件上传已成功，失败来自 WMF 像素解码及旧 VML 预览引用覆盖不足。

## 转换与来源

WMF/EMF 预览字节装入最小临时 DOCX，仅含待转换图，不复制原文或 OLE 二进制；复用已审核的隔离 LibreOffice→PDF→Poppler 转换为 PNG。原 DOCX 和 source SHA 不修改；派生图保留原 paragraph/rId/ordinal、原图 SHA 与转换来源关系。输入头、尺寸、字节、超时及输出像素/大小限制保留，不安装未知转换器、不打开网络或扩原文件访问。

DrawingML 与旧式 VML 按逻辑图片覆盖，不双算 AlternateContent 的同图备用表示；OLE 只读取内嵌预览，不执行对象。任何图像转换失败仍使来源不完整，不通过忽略图片或清 errors 换成功。

## 能力路由

该化学原卷含31个DrawingML及9个VML图引用、旧式对象，超出现有12图视觉输入限制且原生编译器明确不支持这些旧式对象。预处理成功不能自动代表原生绑定成功。

受信服务以原源字节、SHA和XML关系计算版本化 native_capability。支持来源保持旧库存/视觉/编译路径；客观不支持的来源使用既有 structure-only/null proposal 路径，保留全部源段，标 REVIEW、image_understanding NOT_COMPLETE，不截前12张、不提高限额、不按学科猜测能力。无效包、缺引用、外链、哈希变化仍失败，不伪装为兼容降级。原生修复请求不能静默切到null模式。

结构保存时受信服务独立重算能力，拒绝此模式的非null提案，并追加可见未解决说明，原生状态不产生 DRAFT_ONLY_READY。score/结构/schema/编译守卫不放宽。当前可验证范围是完整来源保存与结构提取；原生保真、题图教学语义、整卷90%及答案仍需独立核验。

## 兼容与恢复

无数据库迁移或新Agent框架，无视觉/网络权限扩大；学生作者与盲解不接收原题或私有图片。失败任务保留，新复验通过网页明确的新上传/调用完成，不重发旧UNKNOWN。恢复只撤回本次增量，保留原文件、任务、费用与失败证据。

证据：acceptance-runs/dev12-wmf-repair-20261021；原始失败证据另存 dev12-chemistry-docx-diagnosis-20261021。
