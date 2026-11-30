# 原Word原位换题（Word-only）验收报告

日期：2026-11-14。仓库 `/Users/fangzengxing/zhijuan_spec_v1_4`，分支 main，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`（大量既有未提交修改保留；本报告对应改动未提交、未推送）。任务 DEV-25，Bug `BUG-20261114-016`，决策 `docs/decisions/2026-11-14-word-in-place-replacement.md`。

## 1. 本次范围

- 目标：学生 Word 以冻结原 Word 副本为底稿，删除旧题范围、原位写入当前公开题目；保留卷头/大题框架/页脚/纸张分栏，修复卷头综合说明与命题人丢失；PDF 本轮不生成、不做 AI 视觉复核。
- 实现策略 `word_inplace_v1`（独立契约），布局任务新增 `format='word'`；旧 `word_pdf` 全流程、历史产物、采用/定稿门禁不改。
- 不在范围：PDF 生成/字体分页、AI 逐页复核、定稿采用、答题卡/教师答案重排、模型命题质量、教学签收。

## 2. P0 复现（修前失败证据）

原卷：`九年级数学试卷.docx`，sha256 `52300c6f84d36cc751bb8619a34a5ce33a61ec7a8b23927daeb17381caf5c856`；内容版本 v1（27 题：15+4+8，无分值初稿，时长 120 分钟）。

旧渲染器（整卷清空重建）离线复现产物 `offline/before-current-renderer.docx`（sha256 `342db24…`），前 4 段为：

```
2025年秋季学期九年级期中核心素养质量检测
数学试题卷
(空行)
考试时间：120分钟（无分值初稿）
```

综合说明整句与“命题人”行消失，证据另存 `offline/before-header.txt`。根因：映射把卷头第二行与命题人行归为 `blank`、综合说明归为 `duration`，`render_template_docx` 清空 body 后仅按枚举字段重建。源结构对照见 `offline/structure-compare.md`（原卷 245 部件/113 媒体/114 嵌入对象；卷头 4 段 + 3 个大题标题；132 个正文块）。

## 3. P1/P2 离线原位替换

工具：`tools/word_inplace_offline.py`（不调用模型、不转 PDF）。最终产物 `offline/inplace-final.docx`，sha256 `a39f03dd4ee985e8688e74dc6a48726e7348db473052d8f2ba43efa79047218d`，17656 字节，11 个安全子集部件（无 media/embeddings），确定性 ZIP（相同输入两次运行哈希一致）。

- 题组识别：3 个大题、27 题（1–27 连续，含自动编号题 19/24）、题目范围不重叠；审计 `offline/inplace-final-audit.json`、`offline/inplace-final-plan.json`。
- 卷头：标题两行保留（主标题 + `数学试题卷`）、`命题人：________` 占位并标注“来源署名未沿用”、综合说明保留原句式 → `(全卷三个大题，共27个小题，共页数待核对；满分待评分，考试用时120分钟)`。
- 大题标题按当前章节文本原位更新，`numPr` 关闭避免二次编号。
- 旧题清除：输出 0 媒体、0 嵌入对象/OLE、0 blip；旧题长句 token 无残留（`quality` 检查）。
- 保留检查：页面几何签名（纸张/分栏/页边距）与源卷一致；页脚按计划改写共页数为嵌套 `NUMPAGES*2` 域，其余字节不变（哈希校验）。
- 明文警告：`当前内容仍含已定满分说明，与无分值初稿不一致`（内容文本自带“满分100分”，需内容/评分决定后消除，本轮不改内容）。
- 显式阻断：追加第 28 题后工具返回 `UNSUPPORTED：源卷第3大题检出 8 个题号，当前内容同一章节有 9 题`（`offline/unsupported-count-unsupported.json`），未降级整卷重建。多分节、文本框、共享材料题组、题干未知子节点、保留区未知图形同样在编译器阻断（单测覆盖）。
- 视觉抽查（LibreOffice 仅作页面图片证据，不作为 WPS 结论）：`offline/page-1..4.png`，题目 1–27 与作答区完整、无裁切；LO 对嵌套页码域计算与 WPS 不同（LO 4 页，WPS 3 页），以 WPS 为准。

## 4. P3 生产接线

- API：`POST /v1/workbench/sessions/{sid}/layout-jobs`、`/rebuild` 接受 `output_format: 'word'|'word_pdf'`（缺省 `word_pdf`）；`format` 进入冻结输入、幂等哈希、重建继承与公开投影；Word-only 不要求 `authorize_model`。`continue-review` 对 Word-only 返回 409，避免误入 AI 复核。
- Worker：`format=='word'` 分支在源哈希校验后走 `layout_word_only.run_word_only`，不调用 `_prepare_binding`、`pdf_from_docx`、`source_reference_pdf`、`reviewed_layout`（测试用 patch 断言零调用）；结果 `COMPLETED` + `quality.status=REVIEW/checks_id=word_only`、`visual_review.status=REVIEW(can_continue=false)`、单份 docx 预览。
- 采用/定稿保持原门禁（Word-only 不可采用），未放宽 `layout_adoption_guard`。
- 前端：打印预览 Word 按钮对参考 Word 来源调用 Word-only 任务，成功条件改为 `COMPLETED + checks_id=word_only + REVIEW` 并下载 docx；PDF 按钮本轮禁用并显示“本轮未生成（Word 优先）”；复核面板显示“Word 已生成 · 待 WPS 核对（未做 PDF/AI 复核）”，隐藏 0 token 用量；窄屏对话框可滚动。
- 真实任务（会话 `4058bcab-da02-5c69-81f9-35cd8015309c`）：`c65102c4…`（网页 POST 202）→ COMPLETED，`format=word`；返回预览与下载哈希一致。

## 5. P4 实际页面与 WPS

环境：API `127.0.0.1:8000`（launchd `com.zhijuan.local.api`，改码后重启）、worker `com.zhijuan.local.worker`、Web `http://localhost:3000`；浏览器验收使用本机缓存的 Playwright Chromium（为验收在 .venv 安装 playwright 1.65.1，未写入产品依赖清单），脚本 `browser/check_page.py`，结果 `browser/browser-result.json`（真实浏览器，非 mock）。

桌面 1440×900：编辑步骤 → 打印预览 → Word 预览。网络 `POST /layout-jobs 202` + `GET /layout-jobs/{id} 200`；下载 `desktop-word.docx` 17656 字节 sha256 `a39f03dd…`，与服务端候选及离线确定性产物完全一致；控制台错误 0，失败请求 0。截图 `browser/desktop-dialog.png`、`desktop-after-download.png`。

窄屏 390×844：对话框可完整滚动，`document.scrollWidth - innerWidth = 0`；Word 按钮可用、PDF 禁用同文案；复用同版本结果下载同一哈希；控制台错误 0。截图 `browser/narrow-dialog.png`。

WPS 验收：`wps/wps-verified.docx`（sha256 `a39f03dd…`）用 WPS Office 打开，无修复/兼容提示，直接显示文档。可见页（物理第 1、2 页，双栏）核对：

- 卷头：两行标题、`命题人：________`、`(全卷三个大题，共27个小题，共页数待核对；满分待评分，考试用时120分钟)` 与原文句式一致。
- 页脚：左栏 `数学试题卷 第1页 共6页`、右栏 `第2页 共6页`，嵌套 `NUMPAGES*2` 域被 WPS 正确计算（3 物理页 × 2 栏 = 6 逻辑页）；状态栏 `页面:1/3`、`字数:2088`。
- 题目 1–20 完整可见（选择题 15 + 填空 4 + 解答题 20），第 3 页顶部可见第 21、24 题。
- 证据：`wps/wps-open-page1-2.png`、`wps/wps-footer-pages-1-2.png`、`wps/wps-header-page1.png`；失败留痕 `wps/wps-open-before-footer-fix.png`（首版裸 `NUMPAGES` 公式在 WPS 显示“未定义的 书签”，已改为嵌套域并重验）。
- 未自动滚动到第 3 页底部：本会话无辅助功能（Accessibility）授权，无法向 WPS 发送翻页/滚动事件；第 3 页完整内容以确定性文件、离线逐页图片与文本/书签/留白检查补证，不冒充 WPS 逐页结论。

## 6. 测试与门禁

- `tests/test_word_inplace.py` 7 项、`tests/test_layout_word_only.py` 3 项：契约/范围/不支持/锚点过期/渲染/质量/编号/无模型无 PDF 分支，全通过（`tests/word-inplace.log`）。
- 重写 `tests/test_draft_exact_fonts.py::test_missing_server_fonts_leave_downloadable_word_and_review` 为 Word-only 语义（旧断言指向已不存在的 `layout_worker.render_template_docx`），通过；同文件 `test_word_artifact_saves_even_when_pdf_font_check_fails` 仍是修前既有的 artifact-job mock 契约失败（与本轮无关，未删除、未放宽）。
- 定向回归 45 项：`test_draft_template_safety`、`test_pdf_font_fallback`、`test_draft_container_binding`、`test_draft_template_quality`、`test_layout_adoption_guard`、`test_draft_layout_worker`、`test_blank_space_integrity` 等通过；`test_source_fonts` 与其它套件合并运行时的 1 项字体环境断言失败为本轮前既有隔离问题，单独运行 5/5 通过（`tests/targeted.log`）。
- 前端：`node --test tests/frontend_word_inplace_preview.test.mjs` 5/5 通过；`npm run build --prefix apps/web` 通过（`tests/frontend-word.log`、`frontend/build.log`）。
- `tools/check_code_lines.py`：0 个维护文件超 200 行（`tests/code-lines.log`）。
- 未运行可能调用模型/网络的全量套件；未触发计费生成。

## 7. 未做与已知限制

1. PDF 未生成、PDF 字体/分页与逐页 AI 视觉复核未做（本轮明确范围）。
2. Word-only 结果不可采用/定稿（原门禁保留），因此定稿下载页仍需后续 PDF/全流程；打印预览可直接下载 Word。
3. 综合说明总页数显示“共页数待核对”（不在生成期猜测 WPS 页数）；页脚共页数由域自动计算，WPS 已核对为 6。
4. 源卷 8 逻辑页文本已不在正文说明中，但若用户要求与源卷页数完全一致，需 PDF/排版轮次另验。
5. 仅验证同一题型同题量切片；题量变化、跨分节、共享材料题组、文本框等明确阻断，未做批量模板覆盖。
6. 只验证教师角色；审核/管理员只读禁用态沿用既有实现，未在本轮单独操作。
7. Notion 同步未执行：本会话未提供 Notion MCP 连接；总览/明细卡片与 Bug 卡待同步，已在交付说明中标注。

## 8. 记录、门禁与同步

- `progress/bugs/BUG-20261114-016.yaml` 已登记并置 FIXED；`progress/work.yaml` DEV-25 增加 bug_id、review 摘要与 evidence_refs；`progress/handoffs/DEV-25--word-inplace-replacement-20261114.yaml` 填写 completed/pending/decisions/failed_approaches/evidence_refs。
- `bug_memory.py search`（修复前检索回执 `bug-search.json`）、`bug_memory.py check` PASS；`project_memory.py check` PASS（修前 `progress/extra-tasks.yaml` 中 DEV-29 的 `target_files` 含 `**` 通配导致检查失败，已改为目录路径，语义不变）；`project_memory.py status --write` 已重生成 `progress/current.md`；`project_memory.py finish --task DEV-25` PASS（只读记录检查，不等于产品/阶段签收）。
- Notion：本会话未提供 Notion MCP 连接，总览与 BUG-20261114-016/报告明细未同步；待具备连接后按稳定编号回读更新，不把本地记录当已同步。

## 9. 证据清单

`fixtures/`（content/spec/proposal 等冻结输入）、`offline/`（修前产物、最终产物、计划、审计、结构对照、页图、不支持样例）、`browser/`（脚本、结果 JSON、桌面/窄屏截图、下载文件）、`wps/`（打开截图、页脚/卷头裁剪、被验文件）、`tests/`（定向/前端/行数/检索回执日志）、`frontend/`（构建日志）、`notes/`（只读测绘报告）、`bug-search.json`。
