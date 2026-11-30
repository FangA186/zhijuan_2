# DEV-09 UI阶段交接

执行者：GPT-6.1-sol high。日期：2026-10-10。阶段结果：UI实现和客户端必要检查完成；后端/业务/浏览器未验收。工作状态IN_PROGRESS。
批准：用户指定方案实施，顺序为Sol UI → Luna开发 → Astra独立验收。无计费模型调用、发布、提交或推送。

## 入口与文件

入口 `?view=workbench`；暂不默认切换，Luna联调后决定。旧setup/paper/history/review入口保留。新入口不运行旧useAppState，避免旧草稿标题和自动跳转混入。

- `apps/web/src/App.tsx`：选择独立对话入口，旧App内容保留。
- `apps/web/src/lib/api.ts`、`apiWorkbench.ts`：继承现有API错误处理，新增工作台接口。
- `apps/web/src/types/conversation.ts`：轻量结构、消息、执行结果、文件、统一快照合同。
- `apps/web/src/pages/ConversationalWorkbench.tsx`：桌面历史/对话/文件，窄屏对话/文件，统一头部/任务/审核状态。
- `apps/web/src/pages/conversation/useConversation.ts`：读取会话、提交消息、上传、撤销、历史列表、任务事件、刷新恢复和错误保留。
- 同目录 `ConversationHistory.tsx`、`ConversationMessages.tsx`、`ConversationComposer.tsx`、`ConversationFiles.tsx`：历史选择与对话恢复入口、真实执行摘要、业务指令/附件、原卷/空白模板/生成文件。
- `apps/web/public/vendor/pdfjs/`：官方PDF.js 6.4.299，本机阅读器与来源锁定记录。
- `tests/frontend_workbench_contract.test.mjs`：唯一新增必要客户端合同检查。
- `docs/decisions/DEV-028-conversational-workbench.md`、`progress/{extra-tasks,features,work,current}.yaml/md`及本交接/影响记录：DEV-09范围与阶段事实。

## 下一阶段API合同

基础地址复用VITE_API_BASE_URL，路径以 `/v1/workbench` 表示。新API无mock回落。精确DTO以 `types/conversation.ts` 为准；Luna如调整合同，同步客户端与本交接。

| 方法/路径 | 输入 | 返回/约束 |
| --- | --- | --- |
| GET `/sessions` | 无 | `{items: WorkbenchSessionSummary[]}`，真实会话/历史列表 |
| GET `/sessions/current` | 无 | 当前试卷的WorkbenchSnapshot；可投影兼容旧草稿，不需要先填教材地区 |
| GET `/sessions/{id}` | 会话ID | 同一WorkbenchSnapshot，稳定版本，消息完整历史、最新结构、文件与业务状态 |
| POST `/sessions` | Idempotency-Key | 新建独立会话的WorkbenchSnapshot，不清理旧项目 |
| POST `/sessions/{id}/messages` | `{message_id,target_version,text,role}`，Idempotency-Key=message_id | 实际提交/执行后的WorkbenchSnapshot；role仅视图上下文，后端身份决定权限；文本不能直接写库 |
| POST `/sessions/{id}/uploads` | `{target_version,files:[{filename,content_base64}]}`，Idempotency-Key | 保存原件并主动提交一次结构解析任务，返回真实任务和文件状态；教材/来源地区未知允许保留未知 |
| POST `/sessions/{id}/undo` | `{command_id,target_version}`，Idempotency-Key | 事务撤销最新可撤销执行并返回真实新版快照；冲突不覆盖 |
| GET `/sessions/{id}/events` | EventSource | 标准SSE message或命名snapshot事件；客户端收到后GET最新快照，onopen同样读取；后台无事件心跳不能写成业务成功 |

事件只在QUEUED/RUNNING/RECONCILING任务存在时订阅，终态关闭；事件断开明确显示结果待确认，提供手动重新读取，不自动重发命令或上传。若后端需要会话消息异步工具执行，必须返回活动task，以持续读取执行结果。

WorkbenchSnapshot字段：session_id/exam_id/title/version/updated_at、spec|null、structure|null、messages[]、files[]、task|null、undo|null、review、capabilities。
spec提供教材/年级/学科等；structure.header提供识别出的总分/时长，未知为null；文件version与structure.version对比，旧版本预览标正在更新。
messages.execution包含APPLIED/REJECTED/CONFLICT/PENDING/FAILED、summary、version和invalidated；UI“已保存”只来自APPLIED。模型口头声称成功不会生成成功标记。
files包含kind(original/blank/generated)、status(PENDING/READY/FAILED)、media_type、download_url、preview_url与version；PDF/DOCX可分别占文件条目，DOCX.preview_url必须指向本机转换PDF，原始DOCX仍有download_url。路径必须为当前前端或API源，PDF经本机fetch为Blob交给官方viewer。
capabilities包括can_message/can_upload/can_generate/can_review/can_export与reason；缺失能力视为不可操作。客户端role不会赋予权限，必须服务端验证每个动作。review由服务端真实检查/审批提供，UI不生成PASS。

## 对话业务必须接续

教材/学段/年级/册次/地区/用途/时间/总分/范围；题型/题数/逐题分值/分组/作答区/版式；古诗文/阅读主题/作文/英语词表/附加要求；生成卷题面/材料/答案/评分/排序；审核意见和审核通过；历史查找/恢复；现有全部导出选项，都通过Hermes受约束命令转现有业务服务。
客户端已提供统一文字入口及常用明确指令按钮；按钮不代表后端映射已实现。恢复历史必须绑定真实目标，不得将当前草稿冒充所选历史。
冲突HTTP409/412保持文本/附件，重新读取后由用户发送新版指令；未知失败保留原请求闭包和幂等ID，手动再次发送相同输入仍沿用原版本/载荷，不能因刷新分配新计费键。
轻量结构和空白PDF/DOCX服务尚未实现；正文/答案排除、结构完整/合计校验、严格工具强制返回与关闭思考、事务撤销、检查失效、文件持久绑定及旧项目投影均由Luna完成。

## 必要检查与失败

1. `cd apps/web && npm run build`：首次因5个新增组件未使用React导入失败；去掉多余导入后TypeScript和Vite构建PASS，1757模块。
2. `node tests/frontend_workbench_contract.test.mjs`：PASS，实际调用API适配器核对消息ID/目标版本、撤销载荷、HTTP412不返回成功。未新增多余测试套件。
3. 新增自有代码及App逐文件物理行核对：均≤200，最大App 140行；官方vendor源码豁免。全仓质量套件未跑。

浏览器未验证：本阶段没有操作计费任务、真实上传解析/生成/审核/导出，没有APP-E2E签收。后端尚无workbench路由时页面显示真实读取失败；不得将空状态、构建或合同检查当业务验收。Astra阶段需在实际服务、身份下测桌面与窄屏操作、刷新/冲突/禁用原因、PDF.js viewer、下载、旧数据恢复及控制台/网络响应。

旧DEV-05/08证据不覆盖本方案，不能沿用为本次PASS；新功能last_evidence保持null。接续阶段维护DEV-09记录，完成联调后再独立验收。
