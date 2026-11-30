# 上传必填与附加提示词：Astra独立验收

执行者：`gpt-6-astra high`。日期：2026-10-05。**本轮限定变更 scope_status=PASS，requested_change_verified=true；application_verified=false。** 本报告只验证用户本轮明确要求的“暂关查找参考卷、上传参考卷必填、可选附加提示词”，不签署整个DEV-08或APP-E2E。上一轮真实模型与地区检索失败保留为历史，未作为本轮FAIL或PASS。

依据：`docs/plans/2026-10-05-upload-required-and-additional-prompt.md`，以及MIN-03版本确认、MIN-N05旧证据失效边界；本轮没有MIN-04真实模型生成要求。

## 环境与方法

- API8018、Web3002、PG `zhijuan_dev08_acceptance_20260930`；DB读取先断言current_database并使用READ ONLY。
- Chrome154 headless，新临时profile/CDP9339，session `dev08-upload-astra-20261005`；1440×1000与390×844。测试浏览器对8000请求额外设abort保护，实际没有8000请求；没有操作日常数据库。
- 角色为本地教师工作台，不冒称正式身份鉴权或学生角色验收。未签名、发布、打印或触发模型。
- 新合成PNG走真实上传API，原件走新普通HTTP，浏览器实际展示并主动修改结构后重新确认。没有重试旧受拒blob、file chooser或修改文件访问权限。**文件选择器未验证。**
- 不新增独立保存按钮，不点击UI规划按钮。UI输入验证现有草稿；真实API保存后再刷新UI验证服务端持久化。冻结输入构造、reviewer捕获和纯状态因果检查明确不属于真实模型输出。

## 本轮11项矩阵

| ID | 要求 | 结论 | 新证据及实际结果 |
|---|---|---|---|
| U01 | 前端关闭搜索及后台轮询 | PASS | 新profile预置真实历史search job ID后刷新、进入第二步，桌面/390均无搜索控件。浏览器template-search请求0。prompt-draft-refresh-desktop.json、zero-calls-verdict.json。 |
| U02 | 后端禁用新搜索 | PASS | 有效HTTP POST返回410/REFERENCE_SEARCH_DISABLED；DB任务/outbox/tools计数不增。service/runtime/search/read入口独立无外部调用探针均提前拒绝；遗留queued worker分支用明确标注的内存仓储验证取消且不访问runtime。search-disabled-http.json、search-guard-probe.json。 |
| U03 | 未确认上传不能继续 | PASS | 有效江苏/南京且已确认考查范围时，“下一步”禁用并有可见说明；桌面/390实测。服务端允许存未确认草稿，但其规划负例返回422/REFERENCE_UPLOAD_REQUIRED，无入队。no-upload-reason-mobile.json/png、no-upload-reason-desktop.png、api-checks.json。 |
| U04 | 上传预览确认后续步 | PASS（限定） | 新合成PNG上传201，source_kind=upload、complete=true；上传本身不替换选择。HTTP原件200且字节相同，浏览器1240×1754图像完整加载。API初次确认后，UI再修改标题主动确认到v2，并实际进入第三步；1440/390均可继续。upload-and-source-checks.json、upload-preview-desktop.json、upload-ui-confirmed-desktop.json/png、continued-step3-mobile.png。 |
| U05 | 服务端依据受信来源/完整性 | PASS | 实际stored search来源确认422/REFERENCE_UPLOAD_REQUIRED；实际不完整upload确认422；客户端伪造confirmed_template.source_kind=upload被422拒绝，规格不变。upload-and-source-checks.json、completeness-and-client-source.json。 |
| U06 | 可选提示词类型/长度 | PASS | number/null/object和4001字符均422且回读未改变spec；4000字符、空串、正常文本均200并回读一致。UI maxlength=4000。api-checks.json、prompt-mobile.json。 |
| U07 | UI草稿与服务端持久化 | PASS（分层） | UI输入A、刷新草稿恢复；真实API保存B后UI读取B；移动端输入C后由API保存C。最后清空并保存，UI刷新为空且上传确认有效。不冒称点击了UI独立保存入口。prompt-draft-refresh-desktop.json、prompt-server-refresh-desktop.json、prompt-mobile.json、final-clear-mobile.json/png、final-browser-state.json。 |
| U08 | 修改提示词影响版本/旧计划 | PASS（分层） | 有效同一upload引用下只改additional_prompt，15→16；清空16→17，旧计划不恢复；旧ETag确认412。首次8→9失效由去掉确认造成，不能归因提示词。另用现有ExamStore.update_spec和明确的内存confirmed-plan状态，验证只改提示词会revision+1并清confirmed。api-checks.json、frozen-input-verdict.json、final-prompt-cleared.json。 |
| U09 | 受信冻结输入与盲解隔离 | PASS（构造检查） | 从实际PG canonical spec读取，现有planning/author/reviewer输入构造均收到同一B；之后真实API只改C，旧构造仍为B。blind公开投影不含additional_prompt，参考卷原题未进入作者输入。reviewer只做输入捕获，不是模型执行。frozen-input-verdict.json。 |
| U10 | 零新模型与历史保留 | PASS | 前后6条job完全相同（含版本、run_refs摘要）；outbox15不变且pending0，search tools23不变。浏览器search请求0、规划/生成POST0。本轮只有一次无上传规划负例，422未入队。db-before.json、db-after.json、zero-calls-verdict.json。 |
| U11 | 浏览器与范围诚实性 | PASS（限定） | 1440/390操作入口、提示词、模板确认、下一步、刷新、可见禁用原因、HTTP图像、网络均留证；页面异常0、console warning/error0，无横向溢出。正式认证、真实成卷、APP-E2E、正式学生API和PDF/DOCX不在本轮通过声明。browser-errors.json、browser-console.json、final-clear-desktop.png、final-clear-mobile.png。 |

## 最终持久化状态

- spec_revision=17；additional_prompt为空串，供用户输入；没有撤销版本历史。
- 当前上传模板 `a4a84814-3cbb-4d96-9393-d857b9f026de`，template_version=2、structure_version=2，confirmation `f3bdb5da-a612-4840-a97f-a8de677160e5`。
- 目标地区仍上海市，旧蓝图确认保持失效；没有新规划、生成或搜索模型运行。
- 历史任务、run_refs和检索工具调用不变，未知费用未改写为零。记录数量仅用于证明无新增调用，不代表教学质量或完成度。

## 证据与执行限制

本轮出现的测试驱动预期修正不是产品缺陷：缺模板草稿PUT允许200，应测规划准入；旧If-Match在路由先返回412，而不是预期的domain409。只读SQL探针初次列名错误已按现有DDL改为template_version，未产生写入。没有用这些驱动错误伪造产品FAIL或掩盖产品异常。

真实上传API、HTTP预览与UI确认已测；OS文件选择器未测。真实model处理附加要求、最终题目质量、完整教学成卷及正式权限/发布未测，不能由输入构造或本轮零调用门禁代替。Root的全量离线质量、构建、记录收尾另列，本报告不冒认Astra执行了这些全量检查。

收尾：关闭前再次确认浏览器search请求0、模型准入POST0、8000请求0；22个相关产品源码hash与受检版本一致。只关闭本人的新CDP9339 Chrome，常用Chrome及服务未停止。
