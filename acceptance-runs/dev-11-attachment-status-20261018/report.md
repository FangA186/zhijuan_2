# DEV-11 附件结构状态修复

缺陷 BUG-20261018-004；范围为参考卷附件状态卡与只读 snapshot 投影。

## 复现与根因
主线程实际浏览器上传参考卷时，消息显示“正在进行隔离结构解析”，文件卡显示“格式结构已提取 · 可出卷”。`link_workbench_upload` 的 READY 仅表示原文件保存成功，卡片将其错误解释为结构和生成准入已通过。

## 变更影响
- snapshot 对原件增加 `structure_status`，核对当前 parse job 的会话及 template_id，区分 RECEIVED/PARSING/RECONCILING/FAILED/READY；READY 需要已保存的同模板结构。原文件下载/预览 READY 保持原有含义。
- 图片与文档附件共用状态文案。未解析时显示原卷已接收/结构提取中，待对账不称失败或完成；结构就绪仍说明待确认出卷条件。生成物仅显示文件就绪。
- 无数据库迁移，无模型、Skill、计费和生成权限变更。旧 API 缺少新字段时仅在同模板结构存在时显示已提取，否则显示已接收。
- 新增 attachmentStatus.ts、前端状态单测及 snapshot 定向单测。仓库有大量用户已有修改，未提交或覆盖其他修改。

## 验证
- `node --test tests/frontend_attachment_status.test.mjs`：3 项 PASS。
- `ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_attachment_structure_status tests.test_workbench_snapshot_projection -v`：7 项 PASS。
- `npm run build --prefix apps/web`：PASS。
- `.venv/bin/python tools/check_code_lines.py`：0 个自维护文件超过 200 行。
- 浏览器未验证，由主线程负责真实角色、入口、窄屏、刷新、网络及控制台复验。未重启服务或触发模型调用。

## 决策与恢复
已授权修复误导状态；只读新增字段兼容旧客户端。无不可逆副作用。若回退，恢复本次新增字段与卡片文案即可；不要恢复其他线程对 snapshot 的 native_layout 修改。

## 同根状态事实追加修复
主线程刷新后确认附件显示“结构提取失败”，同时复现预处理失败且零模型调用却显示“已完成分析”“已结合教师配置核对考查范围和分值要求”，header 显示“待上传参考卷”。

- messageSteps 删除仅凭 guidance 存在便生成的已核对课标/分值步骤；无结构时只展示原件的实际 structure_status，不再伪造 0 大题识别。状态折叠区改称“当前处理状态”“项状态记录”，移除全部成功勾选图标。
- guidance 对已收到原件但无结构的任务明确分支：失败为 blocked/解析失败待修复，解析/对账保留真实状态，无任务仍称原卷已接收。失败原因明确“原卷已保存”，不要求重复上传。该阶段卡片显示状态提示，待结构就绪才展示要求确认表单。
- 新增 `tests/frontend_message_status.test.mjs` 与 `tests/test_upload_failure_guidance.py`；5 项前端、13 项后端定向回归通过，行数门禁通过。新增变更不涉及模型/重启/上传操作。
- 主线程负责追加浏览器复验。BUG-004 已有 Notion 同步，追加修复后指纹已变化，必须重新同步并回读。
