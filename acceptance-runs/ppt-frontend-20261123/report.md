# DEV-39 PPT 制作前端对接与桌面验收

2026-11-23，macOS arm64，`main`，HEAD `5dca92db`（工作区含其他未提交工作）。在既有 `/ppt` 页面（DEV-36）上按 `docs/plans/2026-11-23-ppt-frontend-handoff.md` 对接 PPT Master 后端四个接口（DEV-38），保留原首页布局与三张静态参考样页。

## 运行环境与服务说明

- **前端**：本机 Vite 开发服务 `http://localhost:3000`（桌面角色：本机教师，Chrome `157.0.8103.79`，视口 `1440×900`）。
- **本机后端（只读核对）**：`http://localhost:8000` 真实 FastAPI。先查 `/openapi.json` 确认 4 条 `/v1/presentations/*` 路径存在，再查 `/v1/presentations/capabilities` 返回 HTTP 200（`installed=true`，`version=6.7.3`，`commit=622bf0148bca4f697b0184322c7e2aa2a04520a2`）。
- **生成/状态/异常与下载联调**：使用 Playwright 浏览器层路由拦截模拟后端状态机与错误分支，文件下载返回既有离线联调样稿 `acceptance-runs/ppt-master-backend-20261123/离线联调样稿.pptx`（2 页原生可编辑中文 PPTX，13,972 字节）。**全程零真实模型计费调用，未向正式任务队列投递任务。**

## 桌面验收结果

| 桌面场景 | 操作与核对结果 |
| --- | --- |
| 1. 打开首页与 `/ppt?example=report` | 首页保留居中「新建试卷」、纸张背景与顶栏「PPT 制作」入口；点击进入 `/ppt` 仅发只读 `GET /v1/presentations/capabilities`（零次生成 POST）。打开 `/ppt?example=report` 时「工作汇报」排第一；三张 `<figure>` 内均无链接、按钮或可聚焦元素，点击不跳转；「返回首页」恢复首页。 |
| 2. 表单校验 | 空白主题、501 字主题、50001 字参考正文、页数 `0`/`41`/`6.5` 均展示对应中文错误且零次 POST；1 页+空参考正文、40 页+500 字主题均可提交，请求体严格为 `{topic, source_text, slide_count, authorize_model}`，`slide_count` 为整数，`authorize_model === true`。 |
| 3. 首次生成与连续点击 | 按钮旁可见「生成将调用模型，可能产生费用。」提示；连续快速点击 4 次仅发出 1 次 `POST /v1/presentations/jobs`（`Idempotency-Key: dfc1ef2d-4de8-40fb-9eb8-ae590e42c1fb`，202 返回 `job_id: 11111111-1111-4111-8111-111111111111`），随后顺序 GET 轮询 `QUEUED → RUNNING → COMPLETED`。 |
| 4. 响应丢失、刷新与离开返回 | 模拟首次 POST 断网后出现「上次提交尚未确认」卡片并保留 `pendingSubmission`；刷新后无自动 POST；点击「恢复上次提交」以相同 `Idempotency-Key`（`fa097d3b-d966-40f7-9a58-8b0115ec6df0`）与原参数重放并拿到 `job_id`，随即从 `sessionStorage` 清除临时参考正文。已知 `job_id` 刷新零 POST 仅 GET；离开到首页等待 3.2 秒零次泄漏轮询；返回 `/ppt` 后顺序恢复查询（最大并发 GET 为 1，零重复 POST）。 |
| 5. 五种状态与异常分支 | 完整核对 `QUEUED`（排队中）、`RUNNING`（正在制作）、`COMPLETED`（已生成）、`FAILED`（生成失败，含错误码 `DSH_OUTPUT_TRUNCATED`）、`RECONCILING`（生成结果待核对，含错误码 `DSH_TERMINAL_UNKNOWN` 与费用提示、保留任务 ID 及「重新查询」）。覆盖 `installed=false`、能力接口断网（均保留表单输入并提供「重新检查」）、创建 422（映射字段错误）/403/409/503（503 后修改主题生成新键）、状态 GET 500（保留最后已知状态与任务 ID）及 404（停止轮询并保留「清除任务」）。 |
| 6. 成功下载与 409 防护 | 「下载 PPTX」向 `http://localhost:8000/v1/presentations/jobs/11111111-1111-4111-8111-111111111111/file` 请求（无重复 `/v1`，未误指 3000 端口），收到 PPTX MIME 与 13,972 字节文件，SHA-256 与离线样稿一致，ZIP 解析确认 2 页且含可编辑中文文本；重复点击再次下载成功。模拟下载 HTTP 409 JSON 时未保存错误文件、展示「演示文件校验失败」并触发只读 GET 刷新原任务。 |
| 控制台与构建测试 | 正常流程零控制台错误，全部场景零未预期控制台错误与页面异常。`cd apps/web && npm run build` 通过；`node --test tests/frontend_presentations.test.mjs tests/frontend_workbench_chrome.test.mjs` 11/11 通过；`tools/check_code_lines.py` 0 个文件超 200 行。 |

## 未测项与边界

- 真实模型计费生成（真实 DeepSeek/dsh 端到端队列耗时、生成内容质量、真实费用回执）按用户要求未执行，待确认授权后另行验收。
- 未测试远程非本机客户端 403、多标签页并发或窄屏/移动端布局（按项目 2026-11-16 规则默认只验收桌面端）。

## 证据附件

[首页截图](home.png) · [PPT 初始页](ppt-initial.png) · [制作中](ppt-running.png) · [已生成](ppt-completed.png) · [断网待恢复](ppt-pending-recovery.png) · [待核对态](ppt-reconciling.png) · [失败态](ppt-failed.png) · [浏览器记录](browser-result.json) · [变更影响](change-impact.md) · [下载样稿 1](downloaded-1.pptx)
