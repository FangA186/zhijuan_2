# DEV-08 上传文件选择入口视觉调整（2026-10-07）

前端实现已冻结；中断前完成的构建、直接相邻回归及行数检查日志已读取核对，无新代码变动，恢复后没有重复运行已通过检查。真实桌面/390px页面验收由独立Astra负责，本报告不声明APP-E2E通过。

只修改apps/web/src/pages/foolproof-setup/wizard/TemplateUploadPanel.tsx：原裸file选择视觉替换为slate/indigo圆角上传卡片，包含FileUp图标、选择参考卷/已选择N个文件、重新选择提示、格式/大小/有序多图说明及必填badge。主上传按钮调整为indigo主要动作，窄屏全宽、桌面自适应，并显示busy图标和原有状态文案。没有新子组件、新依赖或拖放handler。

卡片内继续使用真实原生multiple file input，accept仍为PDF/DOCX/PNG/JPG/JPEG，原onChange/setFilesChecked保持；input使用opacity=0覆盖卡片，保留原生Tab键盘焦点与文件选择行为，没有display:none或替换成自定义文件协议。使用aria-label和useId关联格式说明，卡片focus-within ring显示焦点；这些是实现方式，实际键盘体验仍须浏览器复验。

原文件类型与10个/单15MB/总30MB限制、上传payload与API、原件预览、省市条件、已确认参考卷门禁、unknown暂停重发与人工重试、retryable处理全部保留。没有触发模型/生成、数据库写入、服务重启、后端修改或Git提交。

## 验证证据

- build.txt：tsc+Vite生产构建PASS。
- adjacent-tests.txt：frontend_upload_required与frontend_confirmed_template既有直接/相邻回归7/7 PASS、0 skipped；未为纯样式新增镜像实现测试或重复全量回归。
- code-lines.txt：全仓维护文件0超过200行；本文件91行。
- source-freeze.json：当前唯一源文件SHA-256与范围，用于识别浏览器待验版本，指纹不代替产品验收。
- TemplateUploadPanel.before.tsx：接手前现有文件快照，保留未提交实现，供局部增量核对。

待Astra实际复验：桌面和390px空文件状态、选中N文件/长名换行、卡片点击与原生键盘焦点/文件选择、禁用原因、原预览与未知状态边界、控制台及无横向溢出。root负责本任务记录/交接与收尾，本代理不修改任务账本或Bug记录。
