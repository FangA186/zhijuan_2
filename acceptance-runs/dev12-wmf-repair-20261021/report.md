# BUG-20261021-001 本地预处理修复

范围：WMF/EMF受控预览转换、VML图像读取及AlternateContent单分支选择。未调用模型、访问数据库、改原件或重启服务；网页尚未复验。

- before-pillow.log 保留真实872字节WMF旧Pillow失败。
- vector-experiment.json：10个原件WMF仅复制预览blob至独立最小DOCX，经现有隔离LibreOffice及有界Poppler转PNG，10/10非空输出。包装不含原正文、OLE、字段或外链。
- real-prepare.json：独立临时store真实完整prepare，原SHA不变，complete=true、errors=[]、6页；40逻辑原图出现位置全部保留（包含不同段落复用关系），10WMF、9VML；另6个页视觉段。pN/rId/ordinal与最终XML读取逐项相等。
- final-tests.log：37定向用例PASS，覆盖新转换限额/期限/单页、VML原始身份、失败阻断、替代表示仅一次、不同位置复用、旧来源与混合上传调用方。
- code-lines.log：维护文件200行上限检查。direct-tests.log保留一次误用不存在测试模块的2项导入失败；最终命令已改为真实模块，全37项通过，未删除失败日志。

安全：只转换内嵌预览，不执行OLE对象；保留原始DOCX和图像哈希/路径。失败仍阻断complete。此处不证明公式语义或原生结构绑定正确；结构能力边界由独立调用方处理。
