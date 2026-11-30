# 参考卷比例预览后端直测

日期：2026-10-14；输入为本地只读版式候选 `acceptance-runs/reference-layout-20261014/layout-metadata.json`。没有读取/写入业务数据库，没有调用命题模型，也没有修改原始照片。

## 结果

- 通过共享renderer生成了可编辑 DOCX 和经本机隔离 LibreOffice 实际转换的 PDF，PDF共3页，对应3张上传照片各一个整图候选viewport；页面方向按本地Vision候选校正，未把照片内文字空带裁切默认为物理分页。
- 3页比例尺寸候选（source pixels）依上传顺序为 `2978×4029`、`4134×2902`、`4029×2978`。renderer仅在临时预览副本上统一缩放至最大1500pt（比例因子0.3628447）；canonical/锁定几何没有回写。
- 预览以虚线框标出未分类的OCR/题区位置，未把OCR文字或原图作为背景写入Word/PDF，因此不带入原卷答案和手写批注。fit report为 `PREVIEW`, `accepted=false`，记录了未分类与低置信元素数。

## 边界

这份预览只证明renderer能按整张源照片比例生成可编辑的候选框架。虚线框还不是原卷的固定印刷文字、分栏、答题线或题区定稿；Vision报告仍有手写状态unknown、页面切分/方向待确认和物理纸张尺寸未知，不能锁版或作为打印卷。需教师确认页面/栏边界、元素类型、题号绑定及纸张物理尺寸后，才能执行最终版式填题和溢出判定。

## 文件

- `reference-layout-preview.docx`：同版式预览DOCX。
- `reference-layout-preview.pdf`：实际LibreOffice输出。
- `page-1.png`、`page-2.png`、`page-3.png`：PDF逐页栅格预览。
- `fit-report.json`、`summary.json`：页数、预览缩放和待确认项。
