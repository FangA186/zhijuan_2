# DEV-09 统一发送独立验收 — Astra 第一轮

- 结论：**FAIL / 暂停待修复**。仅针对隐藏业务按钮和附件文字统一发送，不代签 DEV-09 或真实模型解析。
- 验收者：用户指定 GPT-6-Astra high；未修改产品代码，未提交、推送、迁移或调用真实业务 POST。
- 环境：2026-10-10，Chrome 新建临时 tab 1595130444；隔离 Vite `127.0.0.1:43872`，所有 `/v1` 仅代理到标准库内存 mock `127.0.0.1:43871`。Vite `configFile:false`，空 envDir，显式 API base `/v1`，CSP connect-src 只允许自身和本端口 Vite websocket。mock 无业务包、数据库、模型或转发代码。
- 用户原 3002 页面未绑定、未刷新、未修改输入、未发送附件。

## 必须修复

**P2：新上传消息附件与前端契约不匹配，聊天记录显示空白附件名。**

- `services/workbench/template_upload_link.py:37` 写入 `attachments: [item["asset_id"] ...]`，是字符串数组。
- `services/workbench/repository.py:51` 和 `services/api/routes/workbench_routes.py:86` 原样返回 messages，没有把附件 ID 投影为对象。
- `apps/web/src/types/conversation.ts:31` 规定 `attachments?: { name: string }[]`；`ConversationMessages.tsx:24` 渲染 `file.name`。
- 结果：附件 only 的用户消息正文为空，附件行只显示“附件：”，无法从该消息识别所发文件。文字加附件同样丢失附件显示名；文件本身与文字持久化并未因这个问题丢失。
- 高置信静态调用链证据，**尚未使用真实 API 形状做浏览器失败复现**。已通知主代理转 Luna 修复，遵循阶段串行要求停止继续测试。

## 已通过的限定浏览器行为（模拟后端）

1. Composer 的旧确认模板、规划、开始生成、重新解析、审核说明、审核通过、导出、撤销及独立上传解析按钮均不在 DOM；只剩附件、输入、发送与已选附件移除。
2. 空输入发送禁用；选中合成空白 PDF 后，附件 only 发送可用。
3. 首次附件上传人为返回 503，附件保留；点击只读重新读取后重试，幂等键及整个 payload 完全相同。两次均为 uploads，没有 messages。
4. 成功响应后附件和输入清空，空输入发送禁用。
5. 文字“ 四年级数学，保留参考卷题型，100分。”实际使用无前导空格版本与 file 在同一 uploads 请求；没有额外 messages。
6. 人为延迟响应时，发送显示“等待结果…”并禁用，输入、附件选择、附件移除、历史切换和状态重读均禁用。
7. 无附件纯文字“请保留总分100分。”仅走 messages。

网络证据：`astra-mock-network.json`，合计 4 次测试请求：uploads 503、uploads 200、uploads 200、messages 200。文件内容为合成 PDF，无用户数据。模拟回复“模拟接收成功；未调用模型。”不表示 Hermes/解析成功。

## 未完成与证据限制

- 桌面与窄屏布局、文件/对话与会话切换、只读能力禁用原因、模拟刷新后的状态、控制台/网络收尾尚未验完。
- 第一轮隔离 Vite 从仓库根启动导致 Tailwind 内容扫描配置未生效，视觉截图 **不作为布局证据**。已仅重启自有 Vite 到 apps/web 工作目录，尚未刷新临时页验证恢复；接续时须先刷新临时页并检查样式。此前 DOM 与网络发送行为证据仍有效。
- 本机扩展文件 chooser 被“Allow access to file URLs”权限阻止。没有更改扩展权限，改用仅测试 tab 的 CDP 构造有效合成空白 PDF File 并触发 input change；因此原生文件选择器成功路径未验。临时页关闭即可清除注入与 tab 级视口覆盖。
- mock 初版上传响应使用 `{name}` 附件对象，不能证明真实附件显示契约通过。此差异正是本轮静态核对发现的失败项。
- 没有重复 Luna 已通过的 Node hook / 8 个 fake DB 测试 / build / 行数检查；没有检查其他业务。
- 未运行真实 API、数据库、worker、Hermes、模型计费或发布；原模型/权限/预算服务边界只做直接代码核对，未签真实角色授权与端到端成功。

## 接续方法

- mock 源 `/tmp/zhijuan-astra-mock.py`；内存数据只含合成会话 mock-a / mock-b / mock-denied。控制接口 `/control/evidence` 可只读获取请求，`/control/mode` 只改测试延迟和失败策略。
- Vite 源 `/tmp/zhijuan-astra-vite.mjs`，启动目录必须为 `apps/web`；空环境目录 `/tmp/zhijuan-astra-empty-env`。
- 准确进程与停止方式见 `astra-temp-services.txt`。父代理允许为修复后的接续验收保留这两个纯 mock 测试服务；不停止用户已有服务。
- 待 Luna 最小修复结束，再仅复验附件呈现与上列未完成项。旧 DEV-09 门禁 FAIL 不在本次治理范围。
