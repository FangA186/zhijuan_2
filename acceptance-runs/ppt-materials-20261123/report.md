# DEV-40 PPT 附件与原生套版

2026-11-23，macOS arm64，main，HEAD 5dca92db。工作区有已有未提交修改。教师在 /ppt 上传资料，再选择用途并发起生成。当前合同见 [DEV-40 接入说明](../../docs/decisions/2026-11-23-ppt-master-backend.md#dev-40-参考材料与版式模板)。

| 验证 | 实际结果 |
| --- | --- |
| 普通文件 | 合成 DOC、DOCX、原生 PDF、TXT、PPT 和 PPTX 均能提取指定内容。Word 表格内容可读，GB18030 中文文本可读，旧版 Office 隔离转换成功，旧格式原始字节可回读。 |
| 扫描件 | 合成的图片 PDF 经本机 OCR 读出指定数值 3100。加密、读不完整或超限时不以成功收据提交。 |
| 参考、命题要求与模板 | 隔离 PostgreSQL schema 和脚本化回环模型，经实际 FastAPI、发件箱、worker、受限 dsh 及官方原生导入导出。读取 TXT 内容与 DOCX 要求，在原 PPTX 模板的第一页写入「春季月相」，第二页、母版和主题 XML 与上传文件逐字节一致。按正常下载接口获取 PPTX。 |
| 失败与兼容 | 校验缺失文件、无效类型、非法文件名、超限、附件被修改、错误模板类型、重复附件、缺少原模板回执、外部请求权限及错误处理。原纯文本 Quick 生成、同键重放及下载校验继续通过。 |
| 桌面页面 | Chrome 157，1440×900。点添加文件选取四份合成材料，四次真实上传返回 201。读取中生成禁用，切换用途和移除可用。刷新后选择仍在。模拟创建响应 503 后恢复提交，幂等键与三份附件用途和顺序均一致。仅创建请求被拦截；未产生付费调用。 |

后端测试命令为 `ZHIJUAN_PPT_MASTER_OFFLINE_TEST=1 .venv/bin/python -m unittest tests.test_presentation_materials tests.test_presentations_backend tests.integration.test_presentation_backend tests.test_legacy_document_admission`，23 项通过。前端 `node --test tests/frontend_presentations.test.mjs` 8 项通过，`npm run build` 通过。单独执行旧 Office 和扫描 PDF 文件实际转换核对。已核对本机上传路由、能力响应及前端入口。

## 影响与恢复

- 服务端新增本机教师原始字节上传、只读材料存储、文字提取与用途绑定；扩展 dsh 工作目录及原生套版回执。复用隔离 LibreOffice、Poppler 和本机 OCR。旧任务、原文本接口及试卷数据无迁移。
- 前端复用现有表单、生成按钮、统一错误协议、状态轮询和下载；附件元数据保存在本标签页，正文与文件字节留在后端。界面移除只影响当前选材。回退需先核对有无在途的含附件任务，API 与 worker 配套回退。
- 安装期间本机 Vite 原服务未监听 3000，复用原项目工作台启动方式恢复后完成桌面验收。模板来源校验的负例夹具使用了 macOS 临时目录别名，已改成与真实工作区一致的规范路径再验证。
- 真实付费模型对不同教师材料的理解质量、复杂演示动画与实打未验。本轮未重跑用户原先的 12 页任务。

[页面截图](desktop.png) · [浏览器操作记录](browser.json)
