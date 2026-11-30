# 后端隔离Word转换：黑体与通用字体规则修复

2026-10-16，DEV-11。范围仅`services/template_documents/source_fonts.py`与新增`tests/test_source_fonts.py`；其他生产转换代码、模型、DB及正式样卷未改。

## 问题及修复

实际调用现有`source_conversion.docx_to_pdf`重渲染同一v6学生Word时，先前三页文字/几何相同，但第1/2页像素不同；字体资源里原`STHeitiSC-Medium`被宋体粗体/其他回退取代。之前已验渲染使用的`.runtime/layout-poc/fonts.conf`有`黑体/SimHei -> Heiti SC`及`serif/sans-serif`显式规则，后端仅处理宋体别名，遗漏了这些实际有效条件。

修改前Git状态确认`source_fonts.py`本来未跟踪，保留用户文件；修前完整副本在`source_fonts.before.py`。Bug记忆检索执行`bug_memory.py search --task DEV-11 --query '字体替代 黑体 文档转换'`，无匹配，回执`progress/generated/bug-search/DEV-11.json`。Bug记录/Notion闭环由主代理统一维护，不越本子任务写范围。

修复只增加明确、已验别名：

- `黑体`、`SimHei`、`sans-serif`优先`Heiti SC`，随后保留跨环境可用的`Noto Sans CJK SC`、`STHeiti`候选。
- `serif`与现有`宋体`、`SimSun`、`NSimSun`同样优先`Songti SC`；原宋体后备候选保持。

没有全局unknown-font匹配覆盖；未安装字体。未知字体仍不能据此声称保真。目录发现、受信额外字体目录、字体cache/config位于隔离临时root的规则不变；没有引入用户Fontconfig/include。现有`source_conversion.isolated_command`及网络/用户目录读写隔离未改。

## 失败复现与单测

`tests-before.log`：四项中黑体/通用alias断言FAIL（实际缺失），其余缓存边界、XML转义、缺字体目录失败检查通过。修后`tests-after.log`四项全通过。测试覆盖明确别名、没有未知字体兜底match、配置/缓存均留转换临时root、受信目录安全XML转义、无字体目录时不静默产空预览。

## 真实后端调用与三页比较

直接执行**现有后端入口**`services.template_documents.source_conversion.docx_to_pdf`，输入正式v6学生Word字节，输出本目录`backend-student.pdf`。未调用API/job、未编辑正式Word或教师文件。LibreOffice仍为既有Codex bundled soffice；其子进程网络/用户目录隔离完全沿用生产转换函数。

专用轻量guard：树RSS1GiB、系统available4GiB、无进展90秒。实测完成2.03秒，1秒采样树RSS最大188,907,520B（约180MiB，离散采样非绝对峰值），未触线；`guard/result.json`确认release.verified=true。

参考是已验v6原PDF；两份PDF使用相同PDFium5.14.0、scale1.5重栅格。`comparison.json`实测：

| 页 | 尺寸相等 | 规范化文字相等 | changed pixels | 逐像素相等 |
| --- | --- | --- | ---: | --- |
| 1 | 是 | 是 | 0 | 是 |
| 2 | 是 | 是 | 0 | 是 |
| 3 | 是 | 是 | 0 | 是 |

三页均1190.551×841.890pt；字体家族集合与参考一致，含恢复的`STHeitiSC-Medium`。逐页后端PNG见`backend-page-1.png`等。**本次不以PDF文件/metadata哈希相同为要求**，比较的是实际几何、文字和同栅格像素。先前失败证据仍在父目录`visual-comparison.json`，没有覆盖成通过。

## 边界

这是同一已验v6输入在现有后端转换路径上的字体条件修复，不是四库接入、真实新题生成、网页端到端或所有试卷/字体验收。没有为了追逐差异安装字体、开放用户文件权限、扩大网络或模型授权；首次修复后三页像素一致，无需再进行无意义重复。
