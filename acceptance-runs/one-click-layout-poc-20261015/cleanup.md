# 本轮依赖清理结果

2026-10-15用户要求仅保留PaddleOCR、Docling、Typst、MinerU。本轮实际安装过PaddleOCR；其余三项尚未安装。

已删除本轮独立安装的JDK、Maven、docx4j及全部Maven仓库依赖、安装包、Java验证源码和编译产物，以及专用于该验证的配置/比较工具。

保留PaddleOCR独立环境、其运行与Word导出依赖、12个模型、PDF渲染字体配置、原始试卷、已有测试产物与历史证据。共享缓存没有整体删除。

后续不得因旧方案推荐而重新安装Java、Maven或docx4j；以本次用户保留清单为准。

删除路径详见cleanup-manifest.json；历史installation-inventory.md记录的是清理前状态。
