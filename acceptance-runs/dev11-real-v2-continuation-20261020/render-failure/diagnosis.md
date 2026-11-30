# 原生学生卷3→2页只读开发诊断

2026-10-20。仅读取既有源、成功job及root已导出的failed DOCX/PDF；没有重新渲染、调用模型、改代码/数据库/服务。不是最终视觉验收。

## 已确认的根因边界

原学生源没有显式页/栏break、文本内换行或启用的pageBreakBefore：0个w:br，0个文本内换行，133个pageBreakBefore元素均val=0。分页来自自然流，不是源明确要求三个独立页面容器。

源与实际各141个保留paragraph按顺序一一对应；A3横向、页边距、双栏及栏间距逐属性相等。段落spacing、indent、keepNext、keepLines、pageBreakBefore、widowControl均没有变化。PDF正文仍12pt，未发现以缩字换页数的证据。

源保留正文3797字符，生成正文2040（约减少46%）；仅文字元数据，不是源或新题正文。PDF提取行总数147→126；原第三页只有192个可见字符。结合root查看的第三页仅末尾判断表四行，短生成内容自然回流到两页是当前缩页主因，不是丢段、A3变小或分页指令被删除。原native gate只允许页数完全相等，所以正确拒绝；这并不授权弱化它。

## 空白作答的独立问题

blank动作保留了六个段落；其中五个普通作答paragraph原字符数82/77/77/38/38现在为0，最后分界段原本为空。作答paragraph的360twips行距和其它pPr保留，但原underscore/下划线空格的可见作答线被fill_paragraph整体清掉。混有源标签的blank段不能直接复制整段原文，应只依据受信结构保留作答线/占位与原样式，排除源正文/答案。

由于这些段的段落几何没有变化，不能仅凭可见线消失就认定其贡献了整页高度；恢复作答线是必要的可见修复，但不保证恢复三页。源文本没有硬换行，因此没有“原文换行被fill丢失”的证据。

## 最小修复建议与落点

1. 先独立修正blank结构作答线的保留：native_render的blank分支/专用安全helper，保留原360twips行距和受信占位形状，只处理结构，不复制源题/答案。以原blank owner及answer_space_lines对齐，不新增任意空页。
2. q13标题/题干与选项跨页可由source-proven projected leaf相同的相邻question_heading/question_stem/option段落建立有限keepNext链；链在该叶题选项结束或下一叶题/材料开始时终止。不得把整材料组锁成一个不可分页块，也不调整字体。
3. 真正要求3页同源占高，需要新增受信source frame测量层。目前native source_facts只有source_order/table_coordinates/parts，manifest无段落实际PDF最小占高或页栏anchor，PDF gate只有整页与glyph box检查；没有可直接复用的per-paragraph frame绑定。最小新落点应生成绑定source SHA与paragraph_id的真实page/column分段、行盒/占高、作答frame，再在native renderer保留源最低块高、长内容自然增高。Word没有可直接等同整段minheight的lineRule：不可把整段高度作为每行atLeast行高。短重复tablecell和空白段不能靠纯文字模糊匹配PDF；准确anchor测量不成立时应REVIEW/拒绝。

不建议为凑三页插空页或新增填充内容，不建议盲发新生成去凑字数。任何合法局部内容修订也须明确教学/容量依据，不能代替真实物理frame约束。

详细safe元数据：geometry-diagnosis.json。其PDF image_resources_not_occurrences只是PDF资源数，不是绘制发生次数；本轮图出现次数仍以原mechanical报告（6图）为准。
