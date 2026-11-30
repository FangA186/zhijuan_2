# 试卷库 PDF 预览失败原因与修复（2026-11-17）

现象：试卷库「2026高考数学一卷真题.pdf」点预览，弹窗显示“当前文档暂无 PDF 预览，请直接下载后查看”，只提供下载。

## 原因

- 前端预览弹窗按 `blob.type` 判断能否内嵌：必须包含 `pdf` 或 `image/`。
- 后端 `GET /v1/workbench/reference-library/{id}` 用 `Response(..., media_type="application/octet-stream")` 返回；文件本身是合法 PDF（magic `%PDF-`，954,079 字节），但 **Content-Type 被标成 application/octet-stream**，前端据此判定“不是 PDF”，走了下载兜底。
- 因此不是文件损坏、不是 pdf.js 问题，而是响应类型标注错误 + 前端只信 MIME、不看内容。

## 修复

1. 后端：试卷库文件按扩展名返回正确 MIME（`.pdf`→`application/pdf`，`.docx`→Word MIME，图片→image/*），未知仍 octet-stream；`X-Content-Type-Options: nosniff` 与 no-store 保留。
2. 前端：预览弹窗在 MIME 不是 PDF/图片时读取前 5 字节，若为 `%PDF-` 则重建为 `application/pdf` Blob，避免其他服务端/代理漏标时再次误判；仍非 PDF 才提示下载。
3. 回归：试卷库列表/读取/筛选逻辑不变；“添加为参考卷”仍走同一接口，拿到的 File 类型现在也更正确。

## 验证（PC 桌面 1440）

- 接口：同一文件返回 `content-type: application/pdf`、HTTP 200、954,079 字节（`response-headers.txt`）。
- 真实浏览器：打开试卷库 → 搜索“2026高考数学一卷” → 点预览 → 弹窗内 `iframe` 出现，PDF.js 渲染第 1/4 页，正文可见；不再出现“暂无 PDF 预览”（截图 `preview-fixed.png`）。
- 新增/更新测试：试卷库媒体类型单测 3/3；前端 PDF 嗅探测试 1/1；构建通过；200 行门禁 0 超限。
- 未做：其他 14,873 份试卷逐份预览未逐一测试；仅验证同类 PDF 走同一接口路径。窄屏未验收（按现行 PC-only 要求）。
