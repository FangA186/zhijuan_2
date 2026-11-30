# 同源输入与本轮渲染基线

本轮从顶层input-manifest.json核对四个原件SHA256，未改原件。三图尺寸分别2978×4029、2902×4134、2978×4029，均RGB；完整像素输入，无降采样。

Word原件经本机bundled LibreOffice（fonts.conf使用现有系统字体）本轮重渲染为5页，PDF与5张PNG在word-render/。word-render-guard/result.json记录completed、采样峰值153,796,608 bytes、退出后无本次受控活动进程。非OS硬限额，采样不保证捕获瞬时峰值。

另对原件生成一个独立编辑副本，真实修改现有首个w:t内容，并从保存后文件重新读取验证。原8媒体的SHA256全部保持；没有将图片内部拼音变成可编辑文字。该副本在original-word-edit/edited.docx，编辑检查在edit-check.json，实际PDF与5页PNG在render/；guard采样峰值234,700,800 bytes、completed、释放验证true。修改标记仅为本地可编辑性验证，未原创生成试卷、未替换整套题、未注册学生产物。

PDF-only解析器使用image-pdfs/image-1.pdf至image-3.pdf。ReportLab只包装原JPEG，读取PDF中经ASCII85解包的DCT原始流逐一核对与JPEG原件字节一致，结果见wrappers.json。没有把原图重新编码或缩小。PDF页面物理尺寸按300dpi投放，此物理尺寸是包装参数，不是从原卷推断的真实纸张事实。

准备工具的两次失败保留：image-pdfs-guard/parser.log记录bundled Python无fitz；改用已有ReportLab/pypdf后，image-pdfs-guard-retry/parser.log记录pypdf高级images接口重新封装JPEG导致字节校验失败。最终改为检查底层DCT流，在image-pdfs-guard-rawstream-check/result.json为completed。原JPEG从未改变；这是验证工具路径修正，不是模型解析失败。

以上仅证明输入同源、原件可渲染和原生文本能编辑。尚不证明四库解析质量、版式复原、整卷内容替换或一键成卷。最终视觉由主代理独立审核。

## 主代理独立视觉复核补充

主代理实际查看原件contact和编辑副本第一页后指出：原件5页PDF的第3页只有少量学生尾题，第4–5页含原参考答案；页脚可见“第11页 共24页/第12页 共24页”等源字段，和实际5页PDF不一致。上述5页仅为本轮渲染事实，不能据此称页码正确、完整新学生卷或可交付。

首w:t后追加验证marker将标题中的年份2026分割并导致标题换行；这是刻意改现有真实文本对象的可编辑性探针，其副作用表明“能修改”和“修改后版式保真”不是同一结论。本基线不声称编辑后版式完整保持。后续各库导出也须逐页看布局与页码，不能仅以DOCX重读/生成PDF通过代替视觉验收。所有含原参考答案的文件仅作教师私有测试来源，不注册学生卷。
