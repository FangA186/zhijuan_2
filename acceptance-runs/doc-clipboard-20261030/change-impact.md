# 变更影响

DEV-12 / BUG-20261030-003；main，HEAD随handoff记录，已有未提交变更保留。
行为：对话页DOC文件可粘贴、选择、作为参考卷或补充材料发送。
直接文件：ConversationComposer.tsx、clipboardAttachments.ts、conversationSend.ts、uploadPurposeSelection.ts；新增frontend_doc_compatibility.test.mjs。
共享调用方：文件用途与发送入口；后端validate_files既有转换路径未修改。无数据库、权限、模型、布局、安全边界变化，无新依赖。
验证：report.md列出修前失败、15前端/17后端回归、构建、实际浏览器桌面/582窄屏、真实OLE2转换。
批准依据：用户要求兼容.doc复制。恢复：回退本次前端扩展名/文案改动，不更动历史文件或会话。
未测：用户原生访达/微信文件复制与用户实际文档模型解析；复杂旧版Word版式不在本次验证结论内。
