# Native Word版式事实审计

仅测量，不生成试卷、不改原件、不调用模型、不裁决90%。工具：`tools/reference_layout_audit/`；运行环境复用`.runtime/four-library-poc/mineru/venv/bin/python`的PDFium5.14.0与pypdf6.20.1。所有审查维度默认REVIEW、score=null，防止把相同XML/文本数量当成最终通过。

## 源学生范围

授权原件：`uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx`。学生为body顶层index0–87；index87含学生节属性，index88开始“答案解析：”。扫描原件仅取得授权范围事实，未将答案导入生产模型。

实际源PDF位于`acceptance-runs/four-library-20261015/poc/baseline/word-render/80b2a523-f38c-4dba-a02f-0f9e669c100d.pdf`。完整5页，学生前3页；页脚旧文字11/24不是正确页数基准。

源测量事实保存在`source-baseline/`：学生范围141个段落（含表内和空段）、3个表格、1组学生节属性、6个drawing引用；完整包8个媒体，其中另外2个是答案媒体。学生纸张23811×16838twips、landscape，2栏、栏间425twips、分隔线开启。边距top1304/bottom1134/left2500/right998twips。原件无原生ruby，图内拼音不因保留图像成为可编辑文字。

学生PDF三页均1190.551×841.890pt，图形图像对象数量4/2/0；离散PDFium字形bounds未检出越物理页界或距页缘5pt内字形。该结果不等于无重叠/无裁切，也不证明正确阅读顺序。

## 可复用执行

在仓库根执行（生成文件存在时）：

```bash
.runtime/four-library-poc/mineru/venv/bin/python -m tools.reference_layout_audit \
  --source-docx uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx \
  --source-pdf acceptance-runs/four-library-20261015/poc/baseline/word-render/80b2a523-f38c-4dba-a02f-0f9e669c100d.pdf \
  --source-body-stop 88 --source-page-limit 3 \
  --target-docx acceptance-runs/native-word-20261016/development/student.docx \
  --target-pdf acceptance-runs/native-word-20261016/development/student-render/student.pdf \
  --output acceptance-runs/native-word-20261016/audit/development
```

测量各节页尺寸/边距/分栏、各段落/run直接样式、样式/主题/字体表hash、表格grid/边框/行高及单元格规则、各绘图位置/extent/引用/hash、全包媒体、批注修订、答案节标记；PDF实际页数/尺寸/字体资源、实际字形越界、图像bounds与大背景图候选。直接属性缺失表示继承，不擅自当默认值；属性相等仍须人眼比对实际渲染。

## 审查清单及硬失败边界

页结构20、分栏阅读顺序15、题型题区层级15、表格及答题区20、图形拼音20、字体分页10。程序提供事实，不为未支持项目自动给满分。原答案图hash残留、答案节标记、批注修订、字形越界及>80%页背景图列入hard_failure_candidates，仍由审查者判断语境。丢题、原答案文字残留、重叠裁切及假可编辑图背景须独立语义/视觉/编辑性检查，未命中程序候选不能视为无硬失败。

最终人眼审查及>=90%裁决由主代理负责。开发测试内容来自人工开发载荷，不能称Hermes生产原创出卷通过。工具四项回归测试PASS，见`tool-tests.log`；包含相同XML不能自动PASS、旧答案媒体、表格grid变化和越界/背景图候选契约。

## v2实际复测补充

`development-v2/report.md`及`comparison.json`已记录真实目标：虽然3页纸型/分栏和表格XML保留，仍检出11行exact行高风险（35个非空cell）及排除侧栏/页脚后的空白第3页。程序不会因保留源缺陷判PASS。已补7项回归测试；逐页真实图片bbox变化、字体差异均在比较事实中。最终版是否>=90%继续由主代理审图裁决。

## 最终v6及可编辑性

按主代理要求仅对落盘v6执行一次最终审计，见`development-v6/report.md`。原exact行高和空白正文第3页风险未再触发，仍不给90%自动分数。`development-v6/editability/`保存真实学生DOCX专用副本，修改既有正文词句、保存重读通过，3表6图保持、正式文件hash未改；图内文字可编辑性未证明。
