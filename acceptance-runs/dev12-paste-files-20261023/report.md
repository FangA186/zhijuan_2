# DEV-12 文件粘贴接入验收

日期：2026-10-23。结论：标准浏览器文件粘贴接入已实现，定向测试/构建/浏览器合成事件操作通过；原生微信复制粘贴按用户要求由用户自行操作，尚未验证，不声明完整APP-E2E通过。

## 行为与环境

API8000/Web3002，Chrome教师页面，同一会话0bda5b49-128a-58fc-ae63-612936d9509e。只测试浏览器本地待发送草稿，不上传，不调用模型，不改已完成45问/蓝图/文件。

修复前onPaste拦截默认行为，只读取text/plain；新增失败复现before-tests.log。现在优先读取Files，items作后备，避免同一粘贴双重添加。DOCX/PDF/PNG/JPEG进入现有待发送列表，后续仍需用户点击发送。无扩展名PNG/JPEG命名为粘贴图片；不把带.exe后缀的伪装MIME重命名为图片。支持上限10个、15MB，拒绝空文件；失败整批保留原附件和文字。权限或busy/IME不允许时不添加；浏览器只提供文件标记而无内容时提示下载完成后重试或文件选择。未通过服务端读取file://路径，也不扩展工具权限。

## 验证结果

- Node 26 tests、0 fail、0 skipped（after-tests.log）：Files/items、镜像不重复、图片命名、权限/busy/IME、类型/大小/数量/空文件、纯文本与恶意标记仍作文本、既有@行为和待发送追加。
- npm run build --prefix apps/web PASS；tools/check_code_lines.py PASS。
- 页面加载当前代码，使用真实DOM编辑器和合成ClipboardEvent注入本地测试DOCX；出现附件文件名/类型图标/用途选择/移除按钮，发送可用，但未点击发送。pending-docx-desktop.png。
- 将DOCX用途切为补充资料，发送因既有至少一份参考卷限制禁用，并有明确原因。这同时证明截图2所述纯要求出卷限制仍存在，不纳入本次粘贴完成声明。
- 输入保留文字，粘贴.exe显示alert，原DOCX/文字保持；随后粘贴测试PNG出现第二个附件，错误提示消失。390×844 scrollWidth=390，pending-docx-image-390.png，两个用途选择可操作。
- browser-events.json：Console warn/error为空，捕获区间无POST；没有自动上传或发送。临时viewport已恢复，测试草稿刷新后清空、不写入服务器；用户原有页面草稿未操作。
- 原生微信文件验证NOT_RUN。最初尝试系统文件测试未完成，随后用户明确不用代操作，已停止；未复制/读取用户微信文件或发送任何消息。浏览器虚拟剪贴板无载荷的尝试不算通过，改用合成事件明确标注验证层级。

## 第二张截图核对

apps/web/src/pages/conversation/uploadPurposeSelection.ts仍要求至少一份参考卷；services/workbench/upload_source_purposes.py也拒绝无结构来源的上传。此处仅记录当前约束，不把通知/命题要求文件等同参考试卷。只靠本次输入粘贴修复不能承诺纯文字、图片要求或Word/PDF要求独立出卷；需要后续单独开发与验收。

## 记录与边界

Bug：BUG-20261023-001，范围为粘贴事件处理缺口，保留原失败与新证据；原生来源仍待用户反馈。DEV-12保持IN_PROGRESS。不提交、推送或清理Git；不更改模型、Hermes、预算、数据库或学生公开投影边界。
