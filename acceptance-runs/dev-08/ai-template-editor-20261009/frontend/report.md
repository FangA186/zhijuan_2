# DEV-08 AI 参考卷编辑器前端补完

日期：2026-10-09。范围仅为 `apps/web` 与直接前端回归；没有修改后端、合同、源文件配置或生成文档，也没有调用解析模型、上传接口、计费生成或发布。

## 完成

- 修复 `ApiRegionalTemplates` 两个幂等键参数的 TypeScript 类型推断，恢复前端构建。
- 题组只可合并同一大题内连续的同级小题，并保留原起始位置。非连续选择在界面禁用；跨题操作不会改序。移动题目到当前大题成为无操作。
- 教师新建内容块使用 `source_anchor: null`，与后端当前 TemplateDocument 契约一致；渲染端按可空来源锚点处理。未复现“锚点为空造成渲染异常”，不登记该猜测为Bug。
- 答案与来源待核对区域移到画布下方，不再受桌面“原件对照”折叠控制。公式编辑时同时显示 KaTeX 预览。
- 自动保存定时器、手动保存与确认/采用操作检查输入法组合状态，组合期间不提交。
- 解析结果标记为 `proposal_available` 时只提示并等待教师主动采用；采用前保存当前草稿并二次确认，通过当前 ETag 与版本号调用 adopt，再读取新草稿与任务状态。隔离/丢弃的解析结果不再触发草稿重载。
- 题目属性控件默认折叠，键盘可聚焦题号以展开；大题操作栏支持窄屏换行，材料绑定/解除进入所选题目属性区。
- 原件定位会展开原件面板；正文、表格和配图的来源入口常显并可键盘/触屏操作。原件页预览优先使用后端返回的 `{page,url,preview_asset_id}`。
- DOCX 原件若带派生 PDF 分页 URL，也能在原件对照中分页预览，同时保留打开完整 DOCX 的链接；来源锚点仅含资源 ID 时从第 1 页显示。
- 原卷完整性只按可信 `original` 文件资源的物理页计算，DOCX、派生PDF和页面预览通过 `preview_asset_id` 共用同一检查键，派生PNG与内嵌图不另算原卷页；缺 preview id 时由可信 `source_asset_id` 关联。
- 表格“完成编辑”按钮阻止点击冒泡，点击后能关闭编辑状态。
- 教师答案复用正文的只读块渲染器并使用当前草稿asset URL；支持答案图片、表格及canonical `math.text` 公式。未分类图像在教师区预览并提示整页可能含答案；明确移入试卷时保留image asset、source_ids和来源锚点。
- 编辑器使用React portal脱离向导布局，固定在100dvh视口；头部自然换行，状态条位于正常流，正文为有界滚动区，窄屏整卷、答案和原件面板可通过同一正文滚动访问。
- 异步上传接受后保存最近的上传 ID；刷新恢复若发现本地最近上传与旧服务端选择不同，会优先恢复该上传，不被旧确认覆盖。按模板 ID 查询只公开的latest解析job元数据，再用真实job_id恢复运行、RECONCILING、失败或迟到proposal状态，不重新发起计费请求。
- 解析失败且已有草稿时，摘要同时显示查看原件/草稿和单独的主动重新解析操作；失败原因可随真实job状态恢复。
- 教师答案复用正文内容块的只读renderer，传入草稿assetUrls；显示答案图片与表格，math优先latex、兼容text。未分类图像显示教师端预览和“原图可能含答案”警示，教师明确选择进入试卷时作为image block写入并保留source id与锚点。
- 跨大题移动为复制的材料块分配新ID，避免整卷重复block ID；拆分题组时父blocks提升为章节共享材料，父材料关系并入每个子题，来源ID、锚点、block ID及source_handling节点一并保留。父组分值不匹配或存在组级选项时禁用拆分，避免静默丢弃。
- 大题移动或删除后按显示顺序重排题号；原题目稳定ID不变。
- 更新上传流程的组件测试桩以匹配异步 `onParseStarted` 入口。

## 验证

- 本轮结构与画布定向回归：`frontend_template_document` 与 `frontend_template_editor_layout` 共11/11 PASS，0 skipped。
- section移动/删除题号回归已加入`frontend_template_document`；重排后编号按当前显示顺序连续，删除后从1重新编号。
- 本轮原件页去重和表格关闭回归：`frontend_template_source_coverage` 与 `frontend_template_editor_layout` 共6/6 PASS，0 skipped。
- 最新上传选择恢复与失败草稿入口回归：`frontend_upload_required` 8/8 PASS，0 skipped。
- 教师答案图片/表格/公式与未分类图像保真：`frontend_template_answer_blocks` 2/2 PASS，0 skipped。
- 390px滚动布局与表格关闭回归：`frontend_template_editor_layout` 5/5 PASS，0 skipped。
- 独立结构探针 `astra/frontend-structure-probe.mjs`：重复block ID为空；拆分后共享题干存在，子题保留父材料关联。
- Astra以原独立探针对修后源码复测，结果见 `astra/frontend-structure-regression.json`；原始失败输出与探针保留。
- `npm run build --prefix apps/web`：PASS，TypeScript 与 Vite 构建完成。
- `.venv/bin/python tools/check_code_lines.py`：前端维护文件均未超200行；全仓门禁现被并行backend改动的 `tests/test_template_documents.py`（211行）阻断，本轮未改该文件。
- `git diff --check`：PASS。
- 新建 Bug 记录：`BUG-20261009-001`（构建类型错误）、`002`（非连续题组合并改序）、`004`（答案区随原件对照隐藏）、`009`（材料副本block ID重复）、`010`（拆组丢失父题内容/关联）、`011`（物理原卷页重复计数）、`012`（表格完成按钮冒泡重开）、`015`（任务/选择恢复丢失）、`016`（失败草稿不可打开）、`017`（窄屏编辑器无滚动）、`020`（教师答案内容块渲染遗漏）、`024`（大题重排后题号不更新）。本轮不创建 `BUG-20261009-003`；空锚点是契约适配，没有异常复现。

## 当前未验证

- Astra实际复验的窄屏布局子范围PASS：390×844 overlay全视口、正文scrollHeight 1939、答案scrollIntoView从y1286到y466、原件下一页请求200并显示第2/13页；1440也可滚到答案。证据在`astra/r017-browser-mobile-scroll-probe.json`与panels截图。保存冲突、IME及迟到proposal端到端采用仍待测。
- latest-job读接口尚待真实API/浏览器联调；本轮没有重新运行真实解析或收费任务。
- 后端 adopt 端点尚由并行后端工作完成；本轮只对接其已确认的方法、ETag和payload约定，不宣称HTTP联调通过。
- latest-job读接口前后端HTTP联调与真实模板/FAILED job浏览器恢复待root修完后端合同并启动测试服务后执行；本轮没有重新运行真实解析或收费任务。
- 修后390px实际滚动与头部/banner叠层待Astra在已部署浏览器再次验收。
- 大题移动/删除后的真实浏览器题号刷新待Astra以合成模板重验；原v22错号证据和v23撤销保留。
- 本轮不代表 DEV-08 全任务、真实AI解析质量、原卷完整性或最终出卷通过。

## 变更文件

- `apps/web/src/lib/apiRegionalTemplates.ts`
- `apps/web/src/lib/templateDocumentOperations.ts`
- `apps/web/src/pages/foolproof-setup/wizard/TemplateDocumentEditor.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/TemplateEditorBody.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/TemplatePaperCanvas.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/TemplateQuestionNode.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/TemplateSourceReview.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/TemplateEditorBlock.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/RegionalTemplatePanel.tsx`
- `apps/web/src/pages/foolproof-setup/wizard/useTemplateSelectionRecovery.ts`
- `apps/web/src/pages/foolproof-setup/wizard/TemplateRecordSummary.tsx`
- `apps/web/src/types/templateDocument.ts`
- `tests/frontend_template_document.test.mjs`
- `tests/frontend_template_editor_layout.test.mjs`
- `tests/frontend_upload_required.test.mjs`
- `tests/frontend_template_answer_blocks.test.mjs`
- `progress/bugs/BUG-20261009-001.yaml`
- `progress/bugs/BUG-20261009-002.yaml`
- `progress/bugs/BUG-20261009-004.yaml`
