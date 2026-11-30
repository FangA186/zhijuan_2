# DEV-09 统一发送独立验收 — Astra 最终结果

**本次限定范围 PASS（实际浏览器 + 模拟后端）；真实 API / worker / Hermes 解析链路 NOT_RUN。**

2026-10-10，由用户指定 GPT-6-Astra high 独立验收。第一轮发现 BUG-20261010-005 后暂停，Luna 修复正式结束才继续；本轮没有改产品代码，没有提交、推送、迁移、真实数据库操作或真实业务 POST。本结论不代签 DEV-09 整体，不改变旧门禁 FAIL。

## 范围与结果

| 检查项 | 结果与证据 |
| --- | --- |
| 隐藏业务按钮 | PASS。桌面和窄屏的 Composer 无确认模板、规划试卷、开始生成、重新解析、审核说明、审核通过、导出学生卷、撤销及独立“上传并解析参考卷”；保留附件、输入、发送和已选附件移除。 |
| 附件 only | PASS。空输入发送禁用，合成 PDF 选中后可发；仅产生 uploads 请求，无 messages。 |
| 文字 + 附件 | PASS。同一个 uploads JSON 含 files 和 text；命题要求没有丢失。成功后输入和附件清空。 |
| 纯文字 | PASS。无附件时仅走 messages。 |
| 未知失败与重试 | PASS。人为 503 后附件保留；先重新读取状态再重试，幂等键和完整 payload 相同。这个 503 是测试安排，非产品故障。 |
| busy 防重复操作 | PASS。延迟响应时发送显示等待结果且禁用；输入、附件选择/移除、会话切换和重读均禁用。 |
| 附件呈现合同 | 修复后 PASS。mock 严格返回实际新接口形状 `{asset_id, name}`，聊天显示 `zhijuan-astra-blank.pdf`；文字与文件名刷新后仍可见。 |
| 文件/对话切换 | PASS。桌面原卷/空白模板类别可切换；390px 窄屏文件/对话页签及文件类别可切换。 |
| 未发送输入保护 | PASS。窄屏选中附件并输入文字后切换其他会话，显示“请先发送或清空当前输入和附件，再切换试卷”，URL、文字和附件保持；移除附件并清空文字后可切到 mock-b。 |
| 只读 capability | PASS。模拟 can_upload=false / can_message=false 时附件和发送禁用，title 明示只读原因；切换为管理员视图不绕过。这里只证明客户端遵循服务端能力值，不证明真实身份授权。 |
| 桌面与窄屏 | PASS。1440×900 与 390×844 实际 Chrome 截图确认发送区可见、可操作、旧按钮消失；窄屏 documentWidth=viewport=390，无横向溢出。 |
| 控制台与网络 | PASS（已记录范围）。复验控制台 error/warn 为空；刷新后 189 条资源记录无 HTTP 失败，9 条工作台 GET 均 200、均为隔离端口。修复复验只新增一次 uploads 200，无多余 POST。 |

第一轮未变更的发送逻辑检查沿用当前已有证据，没有再跑完整发送组合、全仓测试或重复开发已通过的构建。第一轮记录保留在 `astra-first-round.md`。

## P2 修复复核

第一轮 `template_upload_link.py` 写入字符串附件 ID，而 `ConversationMessages.tsx` 读取 file.name，导致空白附件名。Luna 已修改新消息为 `{asset_id, name}`；`WorkbenchRepository.get()` 将历史字符串 ID 按同会话 files 投影，DTO 同步。独立阅读真实代码确认无写库迁移、无跨会话文件查找；Luna 两项 fake DB 证据见 `attachments-contract.md`，不重复运行。

浏览器复验使用 `astra-mock-contract-response.json` 形状，并验证提交后的显示和刷新后显示。它证明前端消费真实合同形状正常；历史记录投影属于代码核对与开发 fake DB 证据，没有连接真实数据库验证。

## 隔离与已知验证限制

- 专用 Chrome tab 1595130444，教师视图及管理员视图；合成会话 mock-a / mock-b / mock-denied，不使用真实会话 ID、凭据或用户文件。
- 前端 `127.0.0.1:43872` 通过 Vite proxy 仅连标准库内存 mock `127.0.0.1:43871`。`configFile:false`、空 envDir、API base 显式 `/v1`；CSP connect-src 只允许自身和自身 Vite websocket。mock 无业务模块、数据库、模型或转发路径。
- 所有业务请求均在隔离端口；页面原有 KaTeX 公共静态 CSS 从 jsDelivr 读取，200，不包含业务提交。不将“无真实业务 IO”写成“完全无外部静态资源”。
- 当前用户 3002 页面始终没有被本验收绑定、刷新、改输入或发送附件；8000 API、用户前端、worker/scheduler 均未由本验收操作。
- 扩展原生 file chooser 因缺少 Allow access to file URLs 权限失败；没有更改权限。使用仅临时页 CDP 构造有效合成空白 PDF File 并触发 input change。原生文件选择器成功路径未验证；模拟回复不表示 PDF/Hermes 解析成功。
- 第一轮隔离 Vite 从仓库根启动造成 Tailwind 内容扫描配置失效，旧视觉截图作废。修复测试服务工作目录为 apps/web 后重新实际截图，`astra-desktop.jpg` 已覆盖为正确样式版本。
- CDP 事件游标在刷新后未返回事件，未拿空事件集冒充网络验证；改用浏览器 Resource Timing 状态、mock 请求记录及已显示页面结果，见资源记录与摘要。
- 原模型/权限/预算流程未改变的依据为直接代码调用链核对：上传仍创建 structure_only 解析 job，文字和文件关联消息与 outbox 同事务，哈希绑定文件与文字，未知结果保持对账。真实模型质量、预算扣费、角色认证、终态 worker 回复以及学生产物安全不在本次无副作用实测内。

## 证据

- `astra-mock-network.json`：第一轮 4 次请求（uploads 503、uploads 200、uploads 200、messages 200），同键重试/文字附件同请求。
- `astra-mock-network-retest.json`：修复复验 1 次 uploads 200。
- `astra-mock-contract-response.json`：实际合同形状的模拟响应。
- `astra-network-resource-timing.json` / `astra-network-summary.json`：刷新后的网络资源和状态。
- `astra-browser-retest.json`：复验控制台结果，CDP 空事件限制已在上文说明。
- `astra-desktop.jpg`：1440×900，附件名及文字成功显示，Composer 精简。
- `astra-narrow.jpg`：390×844，聊天/发送区和文件页签布局。
- `astra-narrow-draft.jpg`：窄屏未发送附件及文字保护提示。
- `astra-readonly.jpg`：模拟只读 capability 的禁用态与管理员视图。

## 清理与结论边界

临时 tab 已关闭，tab 级视口覆盖已清除；原 mock PID 17529 因更新附件合同而停止，复验 mock PID 18222 与 Vite PID 17666 已停止。连接检测确认 43871、43872 不再监听，用户服务未停止。

本次要求的精简 Composer 与统一发送交互可按上述限定证据交付。真实上传解析和模型生成尚未执行，不能声明 APP-E2E、Hermes 成功或 DEV-09 全部完成。
