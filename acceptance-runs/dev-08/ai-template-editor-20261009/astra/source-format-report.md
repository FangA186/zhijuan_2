# 其他格式合成来源检查：SRC-003 FAIL

2026-10-09。无答案合成样本，仅调用本地预处理/OCR，不调用模型或数据库。`create-source-samples.py`可重建样本，`source-format-probe.py`可复现。样本有2页跨页材料、普通三列表格、二维分式与上标、矢量三角形；另生成扫描PDF、2张图片和文字+图片混合PDF。

| 输入 | 本地实际结果 | 来源保留结论 |
| --- | --- | --- |
| 文字PDF | 2页、16个text段、alpha/beta跨页标记都在、complete=true | 分数线和矢量三角形边没有可引用source段；只剩零散文字，FAIL |
| 扫描PDF | 2页OCR、5个text段、跨页标记都在、complete=true | OCR上标²变2，分数/表格/图形结构丢失；整页预览仅在pages中，未提供parser可引用image来源，FAIL |
| 多图 | 2张原图、5个text段、顺序标记都在、complete=true | 同扫描PDF；原件虽存储，parser仅接text segments，FAIL |
| 混合PDF | 1个text段+1个image段，原嵌入图可引用 | 可保留图像来源；没有真实AI转写验收 |

SRC-003是parser输入的来源覆盖缺口，不是声称原始文件被删除。`runtime.parse_chunk`仅发送segments；pages中的preview资产不能让模型构建带来源ID的回退图块。只对text source_id验证覆盖可以全通过，却无法证明公式/图形没有静默丢失。

建议受信物理页图回退：每个需要保留的页/图片增加source_id与asset_ref，并由受信服务强制待核对。默认私有未分类，整页可能混排答案，不能直接插入文档或生成投影。明确是保留待核图块，不冒称公式/图表已可靠转写。root按BUG019修复，本报告保留初次失败。

证据 `source-format-results.json`、各 `source-format-*.json`、`synthetic/`原样本与渲染图。
