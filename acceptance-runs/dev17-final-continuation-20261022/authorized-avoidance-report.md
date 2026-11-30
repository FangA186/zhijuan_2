# DEV17 两处授权局部避让

授权依据：用户明确允许“两处局部避让，保留其余原版式”。本报告只覆盖本次呈现修正；真实网页生成、Word/PDF预览下载与最终逐页验收由主代理继续记录。

## 代码范围

`services/reference_layout/native_collision_avoidance.py`，从 `services/workbench/native_generated.py` 在源流恢复后、公开页脚之前调用。只命中归一化 source SHA `d1e546fee7ccd2b0ca665a6a61cddddc81bd05c153b18a72123df530a16852b9` 与 manifest `05db92770822bbfb5de778167e8cdeaa9fdc5b05e505187dcad0f96270c3af63`。另外校验实际 source hash、完整 manifest digest、源 selectors、两幅特定图、197段拓扑、受信新增空行数量、浮动表格范围及原 tblpY。

原候选题、45小问、蓝图、分值、公开文字、可见字体与列宽均保持。学生 Word/PDF 是新的呈现文件，文件哈希应改变，不能混淆为候选题内容变化。

## 两处呈现修正

1. 第4页左下 q18：只回收 xml-p105 由源流恢复新增的4条空行中的1条，使 p106题名、p107题干、p108装置整体上移31.2pt。p114设置15.6pt段前间距以补偿 Word 的跨栏重排，后续右栏及其它图片保持原位。最终装置框为 `[99.350,54.754,506.300,147.404]`，恢复 raw 源约54.8pt的框底，不再压页脚。
2. 第5页右下浮表：只定位 p152..176 的25个单元格段（含空白表头格），行距改为精确13pt。可见字号、文字、列宽、边框不改。为抵消 text-relative 浮表自动重排并留出页脚净距，原 tblpY=905twips 调整为 -481twips。最终全表边框 `[845.300,62.054,1051.550,204.804]`，底边高于页脚。该改变是明确授权的局部例外，不宣称与源表纵向尺寸逐像素一致。

另外，把 p177 三条受信 synthetic padding 中一条移至 p178 纯图段之后，并在 p185增加15.6pt段前补偿，恢复 p178 图原可见Y。该图上移31.2pt；其后的文本与 q21 图均恢复原位。这是撤销我们先前的呈现偏移，不是新的版式例外。

## 真实本地证据

- 最终本地文件：`avoidance-student.docx` / `avoidance-student.pdf`。
- 最终页面图：`avoidance-pages/page-1..6.png`。
- `avoidance-report.json`：来源绑定、恰两处例外、p178源位置恢复、受影响节点、全部公开文字不变、最终 clearance与原机械gate。
- `avoidance-pixel-scope-final.json`：六页在授权目标及p178原位置恢复的矩形区域之外，2倍分辨率逐像素完全不变；第1/2/3页整页逐像素相同。
- 图对象检查：40幅PDF图中，仅第4页q18装置与第6页p178称量图各上移31.2pt；其它38幅图的实际框均不变。
- 42个Word外框及图片 a:xfrm 保持；fresh public srcRect 必须保持来源节点数量并全部为0，非零裁剪或 xfrm 变化被拒绝。原私图裁剪是显式清零后的公开图呈现，不应说原 srcRect 值与新值相同。
- 本地新PDF6页，原 `validate_native_pdf` PASS，errors=[]。新增 clearance检查 PASS；原门禁没有删除或放宽。
- `avoidance-final-tests.log`：10项针对与兼容测试通过，覆盖别源不触发、实际source不匹配拒绝、只回收确切纯空行、frame/crop拒绝及旧导出门禁兼容。

首次局部试验造成后续位移的 evidence 保留。最终变体已用 p114/p185 的具体间距补偿纠正，不能采用前几版 `avoidance-trial` 的截图或差异作为当前结果。

没有模型调用、数据库写入、UNKNOWN费用处理、提交、推送或Git清理。没有自行签署页面验收或教学正确性。
