# 变更影响：试卷库 PDF 预览

实际分支、HEAD、未提交修改：main `5dca92db…`；未提交推送，既有修改保留。任务 DEV-25。

行为改变：试卷库里的 PDF 现在可按正确 `application/pdf` 内嵌预览（PDF.js），不再一律提示下载；非 PDF/未知仍走下载兜底。列表/搜索/筛选/添加为参考卷逻辑不变；前端对漏标 MIME 的 PDF 增加容错。

影响文件：`services/workbench/local_reference_catalog.py`（媒体类型映射）、`services/api/routes/local_reference_routes.py`（返回 MIME）、`apps/web/src/pages/conversation/FilePreviewModal.tsx`（PDF magic 兜底）、测试 `tests/test_local_reference_catalog.py`、`tests/frontend_file_preview_pdf.test.mjs`。

验证：接口 200 + `content-type: application/pdf`；浏览器预览出现 iframe 并渲染第 1/4 页；后端 3/3、前端 1/1、构建、行数门禁通过。未做：全部试卷逐份预览、窄屏（按现行要求不验收）。恢复：还原上述三个文件即可回退；无数据迁移。
