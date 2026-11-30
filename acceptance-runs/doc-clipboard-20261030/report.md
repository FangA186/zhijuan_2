# DEV-12：对话输入框 DOC 兼容

2026-10-30，本地 main；保留大量既有未提交文件。BUG-20261030-003。完成本地修复，未提交/推送，无计费调用。

## 根因与改动

后端早已支持 OLE2 Word DOC 和 RTF 转 DOCX（BUG-20261027-012），但对话前端 clipboardAttachments、conversationSend、uploadPurposeSelection、ConversationComposer 仍只允许 DOCX。补齐 .doc/.DOC 的粘贴、发送、用途分类和文件选择 accept，文案同步；后端内容嗅探/隔离转换、文件数量/体积/权限规则保留。Word图标已有支持，不重复修改。

## 验证

- before.log：新增4条定向用例修前全部失败，覆盖粘贴、参考卷用途、发送和文件选择。
- frontend.log：15项通过，包含原有剪贴板空文件/大小/格式/权限/混合用途回归。
- backend.log：17项通过，涵盖真实格式嗅探、假DOC拒绝、转换失败提示及混合参考卷用途。
- build.log构建通过；lines.log：0文件超200行；detect.json：[]。
- real-conversion.json：本机生成的真实OLE2 .doc，调用既有 validate_files 与隔离LibreOffice转换，输出DOCX并保留文字；没有调用AI。该样本不证明复杂版式/图片/表格保真。
- 真实IAB localhost:3000新验收会话4fc65074-cc3b-5f4a-aa62-c63d0dd503b2：文件选择器添加.doc成功、参考卷默认正确、发送可用。通过CDP向真实输入框派发携带DOC文件的ClipboardEvent，附件显示粘贴兼容试卷.DOC、无格式报错、发送可用。这是浏览器事件测试，未模拟macOS访达/微信的实际文件复制。
- 审核员发送禁用，切回教师恢复；桌面与实际582 CSS窄屏，无横向溢出和console error。请求390但工具实际582，不声称390验证。截图browser-doc.jpg/browser-doc-narrow.jpg。刷新确认input accept仍含.doc；未点击发送，避免触发模型任务，验收临时标签已关闭。

## 失败尝试和边界

最初生成的DOC夹具预期含表格，但转换后没有表格对象；独立导出该DOC到FODT也无表格，说明测试文件在生成DOC时已丢失表格，而非证明本次上传转换丢失。保留fixture-source.docx、fixture-converted.docx和fixture-source-check.json，仅将此测试认定为文字转换验证。

未改用户95d6会话或自动提交其文件；没有该用户实际.doc样本，不宣称其特定文档已解析通过。后端坏文件/转换失败仍会给出明确提示，不放宽内容校验。未重启后端，本次生产改动仅前端热更新。
