# DEV-11 同名附件身份绑定修复

BUG-20261018-006。主线程实际浏览器复现：同一会话第二次上传同名参考卷，message 已绑定新 asset_id，但页面下载地址与状态仍来自第一份原件。

## 根因与行为影响
ConversationMessages 使用 `find(id匹配 OR name匹配)`，旧文件在数组前面且同名，因此先命中旧文件。已将解析函数拆为 resolveAttachment.ts：存在 asset_id/id 时只允许对应 ID 唯一命中；没有 ID 的历史消息仅允许同名唯一匹配。ID 缺失登记或名字歧义时返回 PENDING 占位，不提供其他原件地址，不伪造文件就绪。

只影响对话消息附件绑定；保留全部附件状态、模板身份及下载/预览地址，无服务端、历史导航、模型、权限或数据库变更。仓库已有大量修改，未提交或覆盖其他线程变更。

## 验证
- `node --test tests/frontend_attachment_identity.test.mjs tests/frontend_attachment_status.test.mjs tests/frontend_message_status.test.mjs`：8 项 PASS，覆盖同名不同版本、明确 ID 不存在不得回退、旧消息唯一名称兼容、当前结构状态及链接绑定。
- `npm run build --prefix apps/web`：PASS。
- `.venv/bin/python tools/check_code_lines.py`：PASS。
- 浏览器未验证；主线程负责当前会话真实操作复验及 Notion 同步与任务闭环。未操作任务、上传或触发模型调用。

## 恢复
仅回退 resolver 与调用方本次修改；不覆盖 ConversationMessages 已有 native_layout 或其他开发变更。
