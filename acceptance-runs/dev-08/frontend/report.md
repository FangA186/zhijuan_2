# DEV-08 前端浏览器检查

状态：上传、服务端 PNG 预览、模板主动确认和刷新恢复已在真实浏览器通过；搜索任务/计费流程未执行，最终独立验收由父代理安排 Astra 完成。

## 环境与角色

- 页面：`http://127.0.0.1:3002/?view=setup`，Codex In-app Browser。
- API：`http://127.0.0.1:8018/v1`，父代理配置的 DEV-08 隔离环境 `zhijuan_dev08_acceptance_20260930`。
- 页面角色：命题教师。
- 视口：桌面默认 1280×720；窄屏 390×844。
- 上传文件：合成双页文件 `/tmp/dev08-template-preview-2.pdf`，不含用户试卷或个人数据。
- 未触发模板搜索或命题生成；页面刷新只读取状态。

## 操作与结果

| 操作 | 结果 |
| --- | --- |
| 打开四步向导并进入第二步 | 第二步包含可选上传、必填目标省市、搜索入口、模板原件/结构核对和考查内容；步骤数仍为四步。 |
| 目标省份清空 | 城市选择和“开始新一轮搜索”按钮变为禁用，目标地区提示要求先选择省市；未点搜索；随后恢复上海市/上海市。 |
| 上传合成 PDF | 上传成功，模板 ID `c59c2174-48e9-48ec-9d23-6055b8c88456`；界面显示教材目录“初中数学人教版九年级上册”、年级精确匹配、目标地区上海市/上海市、服务端页数 2、声明页数 2、文本覆盖 2，并显示原件下载链接。 |
| 安全 PNG 页预览 | 首个双页夹具在 15 秒超时；诊断 stderr 为缺少 Adobe-GB1 映射，且隔离 HOME 下没有 Fontconfig 默认配置。它未带可用内嵌 CJK 字体/CMap，不能作为普通成功样本。随后用 CoreText 生成全新双页内嵌 CJK 字体夹具 `/tmp/dev08-template-embedded-cjk-parseable-2.pdf`；`render_pdf_page` 本机渲染两页成功。新模板上传后 `<img>` 走 8018 HTTP pages 路由并加载到 1237×1600；两页 `curl` 均 HTTP 200、`image/png`，文件见 [template-page-1.png](template-page-1.png) 和 [template-page-2.png](template-page-2.png)。未改 timeout；在当前 bundled Poppler 上未验证缺省 CMap 的非内嵌 CJK 文件。 |
| 模板上传和确认 | 新模板 ID `a1851652-1f84-436b-9a58-05bd2eb24986`，asset `0b88baf4-7663-4233-8b6d-ead7c26d0000`；结构解析出两道大题、逐题分值 4/6、总分10。页数2，原卷声明页数未知；查看两页后勾选完整性人工核对，确认按钮才启用。确认成功，页面显示模板已主动确认及“新搜索结果不会自动替换它”。 |
| 刷新向导 | 确认后刷新：第一步恢复“人教版九年级上册”；进入第二步后恢复上海市/上海市，服务端模板 ID、版本 2、已确认只读状态。`GET /v1/exams/templates/current-selection` 返回 confirmation ID `c08f4712-d338-419d-bce4-749653197576` 和目标地区 `310000/310100`。没有自动重发上传、搜索或生成。 |
| 空地区禁用 | 将目标省份切回“请选择省份”后，城市和“开始新一轮搜索”禁用，下一步提示需要地区和匹配模板；未点击搜索。恢复上海市/上海市后才重新可用。 |
| 未知任务状态门禁 | 代码复核发现 `UNKNOWN` 曾显示“勿直接重发”但仍可开始新搜索；现 ACTIVE/UNKNOWN 都禁用新一轮，且 UNKNOWN 明示先重新读取、未明确前不能新搜索。4xx 和 typed `SEARCH_NOT_READY` 明确拒绝单独显示；新请求清理失败草稿，旧 UNKNOWN 待对账请求遇到拒绝仍保留原幂等键。通用503、408/其他5xx/网络中断仍保留同幂等键待对账。纯状态测试覆盖状态分类；真实搜索未运行。 |
| 390px 布局 | 390×844 窄屏侧栏收起；上传、地区、搜索、预览、页数核对、两大题输入、确认和章节卡片均单列可见；无可见横向溢出。确认按钮在滚动到位后完整可见，未确认前显示禁用态，完整性勾选后启用。 |
| 错误与控制台 | 浏览器日志仅保留 17:00、17:09、17:17 UTC 的旧 Vite 热更新期间 React hook 次序错误；当前上传、PNG加载、确认和刷新后未产生新 console 错误。首次坏夹具产生的 PNG 占位符有明确 Poppler CMap/字体依赖原因；旧 blob 导航拒绝未重试，也未改用浏览器/CDP绕行。 |

## Bug 回归证据

- BUG-20261001-001 修前失败步骤：选择“人教版九年级上册”，在范围切换对话框清理旧范围，进入第二步并选上海市/上海市、上传合成模板（旧记录 ID `1546c98d-fc74-491e-8119-deb1a531b579`），然后刷新。修前第一步回到服务端旧规格，教材选择为空；这是已观察到的失败，不以本次通过结果替代。
- 修复后按同一教材/范围切换顺序刷新：第一步恢复“人教版九年级上册”；第二步恢复上海市/上海市与上传模板身份。用新版双页夹具完成主动确认后再次刷新，服务端 current-selection 与页面只读确认状态均恢复。
- BUG-20261001-008 是源码复核发现的搜索状态错误；按实际顺序先加 UNKNOWN/4xx 门禁与单测，再做 `bug_memory` 检索并登记。无 worker 时没有触发搜索来制造真实未知状态。

## 验证

- `npm run build`：通过。
- `node --test tests/frontend_template_search_status.test.mjs tests/frontend_template_sections.test.mjs tests/frontend_scope_switch.test.mjs tests/frontend_readiness_timeout.test.mjs`：7 项通过。
- `.venv/bin/python tools/check_code_lines.py`：0 个维护文件超过 200 行。
- 单独模板搜索/搜索任务恢复、生成：未执行；搜索 worker 未开放，本次也未触发计费调用。
- 模板确认与刷新：已在隔离环境完成，未保存 scope 未确认的整份 spec。
- 原有浏览器 blob PDF 导航曾被拒绝。动作是点击本机页面上的 `blob:http://127.0.0.1:3002/b32186ae-eaf5-4643-ba17-0d320565e723`；拒绝原文：“The browser blocked this navigation; this was not a site-status decision or a user rejection. Browser Use is not permitted on this page. The agent must not attempt to achieve the same outcome via workaround, indirect execution, raw CDP or browser commands, alternate browser surfaces, or policy circumvention.” 此后未重试该 blob，也未改用其它浏览器或 CDP 绕行；本轮只访问服务端 8018 HTTP PNG 页面路由。

## 后续

待在有完整 Poppler CMap 数据目录的环境核验未嵌入 Adobe-GB1 字体的普通 PDF。由 Astra 独立完成桌面及 390px 的交互验收；搜索任务、无结果/超时/RECONCILING 状态和实际进度用量继续保持未验收。
