# 缓存页界run安全拆分

root源码审计实际p65/p122含rPr,lastRenderedPageBreak,t；旧fill拒mixedrun。现render-only helper有限扩展为rPr/t/tab/lastRenderedPageBreak，按原序拆pure相邻runs，复制原runattrs/rPr/原child。cached lastRenderedPageBreak不是w:br，不成为parts新边界，不删除任何页界节点；源bytes/nodehash与预处理等价artifact保持不变。

遇真实br、field、drawing、object等其它child仍拒；tab/cache控制节点不得附加任意attrs/子节点/非空文本。真实normalization-equivalent.docx只读检查p65仍2parts/p122仍1part，cache均位于首个文本之前；新合成fixture按相同rPr/cache/t形状验证实际native DOCX渲染，cache位置、pPr与cache-run字体属性保持，私有旧字全部替换，source不变。

最终58项直链离线PASS、200行门禁PASS（tests.log），含2新增缓存页界、既有tab/fixedlabel/lowercase/initialchoice/circle/option/编号/公开渲染/学生privacy。没有数据库、模型、服务或原件规范化操作。此能力不代表任意页break可忽略，不代签真实42题生成、原版式保真或视觉验收。
