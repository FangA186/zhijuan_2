# 原双栏页脚复刻

范围为 DEV-17 当前45问学生卷页脚；未修改公共候选、数据库、原件、正文或节边界，未发模型调用、未操作Git。

原件的三个页脚各含左右两个镜像Choice/Fallback文本框和第三空框，打印逻辑页号为1/2、3/4、5/6，均共6页。原sanitize将其丢弃后重建PAGE/NUMPAGES，源各节从1起页造成新第4/5/6物理页均写第2页且失去原双栏卷名。

新增 `native_public_footer_source.py` 严格核对每个文本框镜像、连续逻辑页号、有限原锚点/框尺寸/段落属性；源标题只用于本地PDF测量原点，随后丢弃，绝不进入输出或报告。旧年份、原卷名、gfxdata、未知域和外部关系均不透传。标题仅由已确认 `spec.title` 新填。标准无双框源仍沿用原安全sanitize结果。

新增 `native_public_footer.py` 使用白名单DrawingML重建原框，保留第三空框。卷名左右起点来自实际源PDF测量，基线与原件相同，横向误差0.1pt。源9pt页号与左右框的实际PDF位置保持。页号是源模板每节逻辑双栏页号，不能声称物理页连续1至6。

接线在 `render_native_generated` 的source linebox恢复之后、最终PDF机械检查之前。增加独立页脚PDF验证：每物理页两个新公开卷名、原逻辑双页号均存在，且卷名起点/容量符合源原点与原页号框；最终 `native_pdf_gate` 不变。

## 实测

- 19项专用和相关native生成/linebox/boolean集成测试 PASS（integration-tests.log）。包含未知域、文本框正文、镜像不一致、序号不连续、外部关系、非法尺寸、非法标题、无双框兼容、空白PDF不能通过页脚门禁。
- 原45问新文件上纯本地应用：drawingml-probe.docx/pdf。真实未修改 `validate_native_pdf` 返回PASS、errors=[]，6页、0离页字形/图片（drawingml-pdf-gate.json）。这只是机械通过，整卷原版式视觉仍由主流程验收。
- 逐页正文像素完全一致，裁去底部65pt页脚区域后，六页body_pixel_identical均true（drawingml-body-unchanged.json）；不依赖旧机械报告。
- 最终页脚三个part的实际截图 final-footer-page1/3/5.png 已查看，卷名和左右页号清楚，无重叠/裁切；新公开标题比旧含未知年份标题短，原文字起点与原页号框保持。

## 保留的失败

初次VML重建可见页脚正常但在重复页新增离页幽灵字形，真实机械检查拒绝NATIVE_GLYPH_OUT_OF_PAGE。probe.docx/pdf、actual-final-pdf-gate.json、existing-glyph-overflow.json保留为失败证据；此方案已被DrawingML实现替代，不得用其作为最终验收。

本次没有服务重载和网页最终下载。最终全卷仍需在flow恢复修复后重新从真实页面生成、逐页视觉并验证新下载hash。
