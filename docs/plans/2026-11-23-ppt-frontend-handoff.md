# PPT 制作前端接入计划 · Gemini 交接

2026-11-23 · 项目 `zhijuan_spec_v1_4` · 既有页面 DEV-36 · 生成后端 DEV-38

**本轮交付**：用户从知卷首页右上角进入 `/ppt`，输入任意用途的演示主题，可粘贴参考正文，设置页数，主动发起生成；刷新页面后还能继续查看同一任务，成功后下载可编辑的 PowerPoint。PPT 独立于试卷会话，用户无需先创建试卷或选学科。

**后续交付更新（DEV-39 / DEV-40）**：生成表单、轮询、下载与刷新恢复已落地；随后新增参考附件及 PPT 原生套版。页面可添加 PPT/PPTX、DOC/DOCX、PDF、TXT 并指定用途。以下是首次交接时的快照。当前上传及任务扩展字段见[后端合同增补](../decisions/2026-11-23-ppt-master-backend.md#dev-40-参考材料与版式模板)。

## 一、接手时已经有什么

| 部分 | 已实现 | 验证范围 |
| --- | --- | --- |
| 首页与展示页 | 首页保留居中「新建试卷」及纸张背景，顶栏有「PPT 制作」。`/ppt`、`/ppt/` 可独立访问，支持返回首页。三张静态样页涵盖科学课件、工作汇报和产品介绍。旧链接 `/ppt?example=report` 会把汇报样页排在第一位。 | 桌面 Chrome 已检查入口、返回、刷新和静态展示。当前页面尚无生成表单。 |
| 后端接口 | FastAPI 提供能力查询、创建任务、状态查询、下载四个接口，本机教师访问。创建任务支持幂等。 | 本次交接只读核对了本机 OpenAPI，四条路径齐全；能力接口返回 HTTP 200、`installed=true`。 |
| 生成与存储 | 官方 PPT Master 6.7.3 已固定版本；PostgreSQL 任务与发件箱接入 Celery。dsh 在独立工作目录执行 Quick Generate，导出后检查页数、原生可编辑文本、PPTX 结构和文件哈希。 | 既有 11 项检查通过。两页中文样稿使用真实 dsh 和官方导出器，模型响应由本地测试服务提供。真实模型的内容质量、耗时、费用及正式队列端到端生成待验。 |

先确认 Gemini 使用的工作副本包含上述文件。交接时部分实现仍是本地未提交修改，另一台机器仅凭分支名可能拿不到同一版本。项目约束见 [AGENTS.md](../../AGENTS.md)，既有验证见 [后端验收报告](../../acceptance-runs/ppt-master-backend-20261123/report.md) 和 [可编辑 PPTX 样稿](../../acceptance-runs/ppt-master-backend-20261123/离线联调样稿.pptx)。

## 二、Gemini 本轮要实现什么

- [ ] **在现有展示页接入表单。** 主操作为「生成 PPT」，输入项为「主题」「参考正文（选填）」「页数」。用途通过自然语言描述，例如“给管理层做季度经营汇报”。三张样页继续作为静态参考，保留旧链接和返回首页行为。首页布局及出卷流程沿用当前版本。
- [ ] **实现真实请求。** 建议在 `apps/web/src/lib/` 放置 PPT 专用请求函数和类型，复用现有 API 基址与错误解析；页面负责表单与操作反馈。进入页面时只读能力，已知任务只读状态。生成按钮旁用一句短提示说明会调用模型、可能产生费用；由用户点击发起。
- [ ] **实现进行中、失败及恢复。** 根据服务端状态显示排队、制作中、待核对、失败或完成。提交锁覆盖连续点击；获取状态失败时保留任务 ID 和重新查询入口。停止或离开页面时清理轮询和未完成的读取。
- [ ] **实现下载。** 成功后提供「下载 PPTX」。按后端文件响应处理二进制数据；错误响应走项目统一错误解析。同一个已完成任务可以再次下载。
- [ ] **完成桌面验收。** 除前端构建与针对性测试外，在实际桌面浏览器核对输入、点击、网络请求次数、刷新恢复和下载。证据写入新的 `acceptance-runs/` 目录，并注明使用的服务和模型类型。

**首版之外的能力**：文件上传、上传并套用自定义 PPT 模板、生成结果的在线逐页预览与编辑、单页重做、历史 PPT 列表、取消任务、PDF 导出、外部配图、旁白和视频，当前四个接口均未提供。后续若立项，先补对应后端合同。当前三张样页是预置展示内容。

## 三、四个接口怎么接

API 基址取 `VITE_API_BASE_URL`，现有默认值为 `http://localhost:8000/v1`。下表路径接在该基址之后。前端开发页默认在 `http://localhost:3000/ppt`。远程访问受本机教师权限约束。[后端路由](../../services/api/routes/presentation_routes.py) · [本机 Swagger](http://localhost:8000/docs#/presentations)

| 方法与路径 | 返回 | 前端处理 |
| --- | --- | --- |
| GET `/presentations/capabilities` | 200；含 `skill`、`installed`、`version`、`commit`、`engine`、`profile`、`inputs`、`output` | `installed` 表示 Skill 的本机安装状态。为 false 时说明组件尚未就绪；查询断网时提示重新检查。两种情况都应保留表单输入。 |
| POST `/presentations/jobs` | 202，返回任务对象。必填头 `Idempotency-Key`（非空白，最多 150 字符）及 `Content-Type: application/json` | 同键同参数返回原任务，哪怕任务已经完成；按返回的实际状态继续。 |
| GET `/presentations/jobs/{job_id}` | 200，返回当前任务对象；不存在为 404 | 对已知 UUID 查询。接口没有进度百分比、逐页事件或预计完成时间。 |
| GET `/presentations/jobs/{job_id}/file` | 200，PPTX 二进制附件；未完成、文件缺失或哈希不符为 409 | 成功响应按 Blob 下载，及时释放对象 URL。先检查 HTTP 状态，避免把错误 JSON 下载成 PPTX。 |

**提交示例**（合同示例，运行会产生真实任务）：

```json
{
  "topic": "向管理层汇报第一季度项目交付，突出延期原因和下一步决策",
  "source_text": "一月交付12项，二月15项，三月18项。",
  "slide_count": 6,
  "authorize_model": true
}
```

`topic` 去首尾空白后 1–500 字；`source_text` 可省略，默认空串，最多 50000 字；`slide_count` 是 1–40 的整数，默认 8，表单需把输入转成数值；`authorize_model` 必传布尔值 true。额外字段会被拒绝。无须传试卷 ID、模型名或 API 密钥。

**任务响应字段**：

```ts
type PresentationStatus =
  | 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'RECONCILING';

interface PresentationJob {
  job_id: string;
  status: PresentationStatus;
  created_at: string;
  updated_at: string;
  skill_commit: string;
  error_code?: string;
  artifact?: { sha256: string; size: number };
  download_url?: string;
}
```

只有成功态带 `artifact` 与 `download_url`。下载路径从 `/v1/` 开始，可用 `new URL(job.download_url, apiBaseUrl)` 解析至 API 所在地址；直接交给页面相对路径会误指向前端的 3000 端口，简单拼接又会重复 `/v1`。生产接口的任务回包没有主题和原文，刷新后如需展示主题须由前端另行保留。[任务响应投影](../../services/presentations/jobs.py) · [现有 API 基址](../../apps/web/src/lib/apiBase.ts) · [统一错误解析](../../apps/web/src/lib/publicError.ts)

## 四、状态、重复点击和断网

| 情形 | 页面行为 | 可执行操作 |
| --- | --- | --- |
| QUEUED / RUNNING | 显示「排队中」或「正在制作」。建议每 2–3 秒查询一次，等上次查询完成再发下一次 | 查看状态；刷新恢复 |
| COMPLETED | 停止轮询，显示下载按钮 | 下载或重新下载同一文件 |
| FAILED | 停止轮询，显示短错误说明；`error_code` 用于定位故障 | 用户修改后可主动发起新的生成 |
| RECONCILING | 显示「生成结果待核对」，保留任务 ID | 手动重新查询原任务；此状态可能已经产生费用 |
| 状态 GET 超时 / 5xx | 保留最后已知状态，短暂退避后重读或提供「重新查询」 | 只重试 GET |
| HTTP 403 / 404 / 422 / 503 | 分别处理本机权限、任务不存在、输入无效及服务未就绪；读取 `error.message`，字段问题可看 `error.field_errors` | 按当前问题恢复 |
| HTTP 409 | 创建接口表示同一键对应了不同参数；下载接口表示任务或文件暂不可交付 | 创建时核对本次提交；下载时重读同一任务并提示文件问题 |

**最重要的边界是 POST 已发出但响应丢失。** 第一次提交时以 `crypto.randomUUID()` 生成键，冻结本次规范化的请求参数，保存待确认提交。推荐使用当前标签页的 `sessionStorage`，收到 `job_id` 后用任务 ID 替换待确认提交，并清理临时原文。用户主动恢复未知提交时仅重放原键、原参数；修改主题、原文或页数后属于新请求，须由用户再次点击生成。拿到 ID 后，刷新、组件重新挂载、React StrictMode、轮询失败和下载失败一律只查询原任务。恢复已完成任务无需再次授权生成。

## 五、验收清单

| 桌面场景 | 合格证据 |
| --- | --- |
| 打开首页和 `/ppt?example=report` | 首页入口和背景符合当前设计；静态样页不可点击；旧链接能打开，返回可用；打开页面零次生成 POST。 |
| 表单校验 | 空白主题、超长输入、0/41/小数页数有清晰反馈；1 页、40 页、空参考正文可提交；请求 JSON 类型正确。 |
| 第一次生成和连续点击 | 用户看到计费提示，连续点击只创建一个逻辑任务；记录请求键、202 回包和随后 GET 的任务 ID，验收记录使用合成内容。 |
| 响应丢失、刷新和切换页面 | 创建响应丢失后以原键恢复；已知 ID 刷新只 GET；返回页面后没有并行轮询或重复计费提交。 |
| 五种状态及网络异常 | 状态均有对应反馈；FAILED 和 RECONCILING 可区分；404、409、422、503 与断网均保留合适的恢复操作。 |
| 成功下载 | 从 API 地址收到 PPTX MIME 和非空文件；可打开，页数与请求一致，文字可编辑；模拟下载 409 时不会保存错误文件。 |

建议用浏览器请求拦截或隔离测试服务覆盖错误分支，并用已有离线样稿验证下载。真实模型质量验收另行获得用户授权后执行。上一轮旧服务对错误请求触发过额外模型用量，因此联调顺序是先读 `/openapi.json`，确认存在四条路由后读能力接口。提交前运行 `npm run build`（在 `apps/web/` 下），按项目约定记录桌面浏览器角色、步骤、网络、截图与未测项。[已知问题与用量记录](../../acceptance-runs/ppt-master-backend-20261123/report.md)

**接手入口**：[PPT 页面](../../apps/web/src/pages/presentations/PresentationEntry.tsx) · [静态样页](../../apps/web/src/pages/presentations/SlideExamples.tsx) · [页面路由](../../apps/web/src/main.tsx) · [后端接入决策](../decisions/2026-11-23-ppt-master-backend.md) · [后端离线联调测试](../../tests/integration/test_presentation_backend.py)
