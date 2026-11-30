# 2026-10-09 来源预处理回归：FAIL

检查输入为 `source/primary-font-config.pdf` 和 `source/primary-source-bundle.json`。PDF SHA-256 `7a7f9d25b6e086d3c26f28283c01ccb0ba410db71ca86c155e54af0a3faa9b93`；其余指纹及逐段结果在 `source-regression-data.json`。

**SRC-001 字体不可见的原症状已修复；本轮仍发现 SRC-002 原文错序阻断。**

已独立渲染并检查全部13页：正文中文恢复可读，图片文字选项、浮动插图和三图作答示意仍在；11个嵌入图片资源均保留，source引用无未知asset。原卷被重新分页，当前13个物理页与页面原打印页号不是同一概念；不承诺Word精确分页。第一页标题和密封线/学校栏略重叠，正文可核对，另有3段未知页码的OOXML补充来源保留了页眉类文字。

SRC-002：部分中文属于混合字体run，PDF提取将这些字搬到行尾或独立行。`p1-t2`的大题说明和`p7-t2`、`p7-t4`的共享阅读长文均存在词字错序；不能把这种来源交给模型自行猜顺句子。独立对照原DOCX的133个非空段落，103段规范化文字精确出现在bundle；29段的12字符片段覆盖低于75%。这个段落比较用于发现顺序异常，并非自动判定教学内容的完整性。

生产门禁的99.56%是全卷字符多重集合覆盖，无法验证顺序。当前bundle仍`complete=true/errors=[]`，因此不能签收来源完整。只读探针验证：pypdf `extraction_mode='layout'`仍错序；pdfplumber默认提取也将fallback字独立成行。应修正文来源顺序或采用OOXML权威正文与可核对PDF定位，不能把模型补写作为物理提取修复。

证据：`source-regression-data.json`、`source-page-01.png`至`source-page-13.png`、`source-all-pages.png`。未执行模型、数据库写入或浏览器行为验收。2026-10-07原FAIL继续保留，不覆写。
