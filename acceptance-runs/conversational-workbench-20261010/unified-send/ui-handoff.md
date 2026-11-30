# 统一发送 UI 阶段交接

- 任务：DEV-09 / FEAT-CONVERSATIONAL-WORKBENCH，整体继续 IN_PROGRESS。
- 现场：main，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`；组件原为用户既有未跟踪文件，保留其他修改，未提交或推送。
- 授权：用户要求所有业务操作交给 AI 对话；选择参考卷附件后点发送默认上传解析，无额外确认弹窗。

## completed

- `apps/web/src/pages/conversation/ConversationComposer.tsx` 删除确认模板、规划试卷、开始生成、重新解析、审核说明、审核通过、导出学生卷、撤销，以及独立“上传并解析参考卷”按钮。
- 保留附件列表、移除按钮、输入框、发送按钮与原有布局和无障碍标签；表单只调用 `state.send()`。
- 有附件按 `can_upload` 判断，无附件按 `can_message` 判断；仅附件允许发送，空输入或忙碌或缺失 capability 禁用。
- 附件提示改为“添加参考卷后发送，自动解析；也可以同时写下命题要求。”

## pending / 下一阶段合同

- Luna 接入 `useConversation.send()` 附件分支：当前 hook 仍要求非空文本并只发送消息，本阶段 UI 不代表上传行为完成。
- 带附件发送应上传并默认解析，携带同时输入的命题要求；仅附件也有效，无附件维持原消息流程。
- 保留文件格式/15 MB 校验、后端权限、版本、预算、幂等和结果未知时的对账边界；失败保留附件与文本，禁止盲目重发。
- 接入后运行完整类型检查与 build；Astra 最终按桌面/窄屏及受影响角色验收禁用原因、导航、网络响应、刷新与控制台。
- 未改导航、文件预览、下载链接、接口 schema、生产模型/Skill 或数据库；无需迁移。移除独立 UI 入口后必须接上统一发送，才能完成用户行为。

## decisions / failed_approaches / evidence_refs

- 只改组件和本阶段交接证据；未新加依赖、未修改账本或登记完成。
- Node v24.18.0，TypeScript 转译无诊断；React 服务端静态渲染 10 组断言通过：空输入、空白、文本、仅附件、附件加文本、上传禁止、消息禁止、缺失 capability、缺失上传 capability、busy；确认业务按钮不存在且附件移除标签保留。
- 首次 CommonJS 导入现有 lucide-react 被其 ESM 包声明拒绝；改用现有 ESM 导出后检查通过，未改依赖。
- 证据：`ui-static-check.txt`。组件 39 个物理行，低于 200 行。
- 浏览器未验证；未运行完整 build、全仓测试、真实模型、上传/发送请求、数据库或配置凭据读取。此次为 UI 阶段交接，DEV-09 尚未完成，后续整体交付时执行 finish 门禁。
