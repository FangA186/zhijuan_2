# DEV-09 附件消息合同修复

- Bug：BUG-20261010-005，P2。Astra 的独立 mock 验收发现高置信合同不匹配；报告没有真实 API 失败复现。
- 根因：上传事务把附件存成 asset ID 字符串，`ConversationMessage.attachments`/消息组件要求含 `name` 的对象。
- 修复：新消息在原子上传事务保存 `{asset_id, name}`，名称取经过 `validate_files` 的 `file_refs[].filename`；旧字符串 ID 只在 `WorkbenchRepository.get()` 时通过本会话文件记录投影，不改数据库、不迁移。
- 回归：用 fake SQL connection 调用真实 `link_workbench_upload()` 并检查其插入的持久化 JSON；另读真实 repository GET 路径验证旧记录投影。未调用数据库、API、worker 或模型。
