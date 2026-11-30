# Word 原位换题首版返修验收报告（R1–R4）

日期：2026-11-14。仓库 `/Users/fangzengxing/zhijuan_spec_v1_4`，分支 main，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`（所有既有未提交修改保留；本轮改动未提交、未推送）。
依据：`docs/handoffs/2026-11-14-word-inplace-repair-plan.md`。任务 DEV-25；关联 Bug `BUG-20261114-016`（卷头/署名闭环）、新增 `BUG-20261114-017`（旧答案残留）、`BUG-20261114-018`（局部格式丢失）。首版报告与证据目录 `acceptance-runs/word-inplace-20261114/` 未被覆盖。

## 0. 修复前失败复现（先测后改）

用方案第 6 节脚本（仅合成数据、无模型/PDF/网络），修前输出保存在 `before/repro-output.txt`：

```
R1: REVIEW [] True      # 旧答案原样进入学生Word，quality 无问题
R2: None None [None]    # 18pt/30pt/20pt 直接格式全部丢失
```

修前产物保留：`before/R1-leak.docx`（sha256 `927b3647…`，含“此为旧卷私有答案”）、`before/R2-format.docx`（sha256 `71be47cd…`）。同一复现先转为 22 项会失败的回归测试（`before/regression-before.log`：13 fail + 4 error），再修改实现。

Bug 检索回执：`bug-search.json`（`bug_memory.py search --task DEV-25 --query '原位换题 旧答案 残留 保留区 段落格式 继承 署名 命题人'`，31 条匹配，无同根因记录）。

## 1. R1：保留区旧答案泄漏（修复完成）

实现（`services/draft_first/word_inplace/safety.py` 等）：

- 保留区逐块具名分类：`blank`（空白）、`rule`（结构线）、`label`（姓名/班级/学号/考号/座位号/得分/评卷人/总分/装订线/密封线）、`instruction`（仅“请将答案填涂在答题卡上/纸”这类明确公开说明）；其余可见文字一律 UNSUPPORTED 并给出 `block_id` 与文字摘录，不猜测、不无声删除。
- 明确答案/解析标记（参考答案、答案与解析、评分标准、评分细则、评分参考、解析：）按受信规则登记为 `remove`，渲染器实际删除该区块；`coverage` 记录 `action/form/reason`，schema 同步。
- 质量检查重写：不再把保留区全部文字加入允许集；校验允许保留的框架区块指纹仍在、被剔除文字消失、答案标记词出现在学生卷而当前公开内容没有则失败；卷头页脚按标题后缀与页码框架审计，含答案或未知文字的页眉/页脚直接阻断。
- 隐藏文字、修订标记、批注、文本框、保留区图片/嵌入对象明确拒绝；customXml 等非公开部件移除并进入 warnings。
- Worker 顺序保证：`build_inplace_word` 在返回前完成安全检查，`run_word_only` 之后才保存预览；失败任务 `store.saved == []`（测试覆盖）。

回归用例（`tests/test_word_inplace_safety.py` 10 项）：

| 用例 | 结果 |
| --- | --- |
| 大题标题后参考答案块被受信剔除、DOCX 无原文、plan 记录 remove | PASS |
| 无“答案”关键词的短答案表（速查：1.A 2.B 3.C）UNSUPPORTED 并给位置 | PASS |
| 未知卷头说明 UNSUPPORTED 并给 block_id | PASS |
| 合法学生信息栏保留（form=label） | PASS |
| 公开考试说明保留（form=instruction） | PASS |
| 新题合法包含“参考答案”字样不误判 | PASS |
| 保留区隐藏文字阻断 | PASS |
| 页脚含“参考答案：A”阻断 | PASS |
| 源包含 comments.xml 阻断 | PASS |
| worker 安全失败不保存新学生预览 | PASS |

真实九数原卷经核对无旧答案/批注/修订/隐藏字/文本框载体（`read_source` 视图），生产样卷不触发剔除，保留区安全分类为空集；属于载体缺失而非跳过检查。

## 2. R2：原题局部格式继承（修复完成）

实现（`services/draft_first/word_inplace/styles.py`）：

- 为每道题范围提取 `stem / option / subquestion / answer / image` 角色原型（段落 pPr + 主 run rPr），清洗掉 `numPr/sectPr`、隐藏/修订属性与不可控边框；plan 的每道题记录 `styles`。
- 渲染新题后按书签映射角色合并属性：已有语义属性优先、缺省项从原型补齐；随后用当前内容显式格式覆盖。优先级：用户显式 > 当前语义 > 原题角色 > 默认；答题区不套原型，保持 18pt 固定留白行；编号不复制、不重复。
- 真实样卷新题 run 继承来源 10.5pt，无固定行高裁图；页图见 `offline/page-1..4.png`。

回归用例（`tests/test_word_inplace_format.py` 6 项）：18pt/30pt/20pt 直接属性继承、两道题不同格式分别继承、段落样式引用（Quote）保留、用户显式字号/段前优先、编号不重复、作答留白仍 ≥4 行 18pt —— 全部 PASS。

## 3. R3：命题人可操作闭环（修复完成）

实现：

- 新入口：网页初稿编辑工具栏「卷头署名」弹窗（`PaperHeaderPanel.tsx`），三选一：沿用原卷署名 / 填写新署名 / 留空；说明“来源署名仅作参考，不自动认定为新题作者”；只读角色禁用并有原因。
- 受信 API：`POST /v1/workbench/sessions/{sid}/paper-header`（`workbench_paper_header_routes.py` + `repository_paper_header.py`），仅接受 mode/name，后端校验长度 1–40、字符集与控制字符，不接收 XML；保存时锁定会话/版本、要求内容已生成、空闲任务，并记录来源 sha256 与来源署名原文（沿用模式）；改动后 `_invalidate` 使旧文件/确认过期，写幂等命令与状态。
- 冻结与到期：署名选择进入 `spec.paper_header`，编译进 `plan.header_author` 与 `plan_hash`、布局任务结果 `compiled.header_revision`；公开状态暴露 `header_revision`。Word 预览前端复用条件增加 `header_revision` 相等，署名变化即重新生成；worker 在完成前比对当前 `paper_header.revision`，不一致则 FAILED“署名设置已变化，本次Word已过期”，不保存产物（`tests/test_layout_word_only.py::StaleHeader`）。
- 兼容：旧 spec 无字段 → 占位 + pending notice；沿用模式在源 sha 变化时失效为占位并提示重新选择；重新生成内容时继承已保存署名（repository_jobs complete_generation）。
- 身份边界：本机工作台尚无服务端身份体系（FEAT-AUTH NOT_STARTED），API 沿用 `local_teacher` 本机限制；只读即“非教师视图”，前端禁用，服务端身份校验属既有缺口，未在本轮扩大权限。

真实网页验收（`browser/author-acceptance.json`，教师角色，点击操作）：

| 分支 | 操作 | 下载 Word 卷头 | 哈希与服务端候选 |
| --- | --- | --- | --- |
| 沿用原卷署名 | 点「沿用原卷署名」→保存→打印预览→Word | `命题人：陆良一中陈艳文` | 一致（sha256 `3063e3cd…`） |
| 填写新署名 | 输入「陆良一中 陈燕文」→保存→生成 | `命题人：陆良一中 陈燕文` | 一致（`8d625ec0…`） |
| 留空 | 点「留空」→保存→生成 | `命题人：________` | 一致（`3f794279…`） |

- 刷新后仍显示已保存选择（desktop 当前“沿用原卷署名”、narrow 当前“命题人：陆良一中 陈燕文”）。
- 只读角色（审核员）：署名单选/保存按钮禁用、显示“当前角色只读，署名由教师设置。”；打印预览 Word 按钮禁用并显示“当前角色只读，请由教师生成文件。”；PDF 显示本轮未生成。
- 修改署名后前端不再复用旧 Word 候选（`frontend_word_inplace_author.test.mjs` 覆盖 header_revision 不匹配即新任务）。

## 4. R4：验收补齐

### 4.1 浏览器（真实页面，Playwright Chromium，非 mock）

- 桌面 1440×900：编辑 → 卷头署名 → 三分支保存/生成/下载；横/纵向溢出 `scrollWidth-innerWidth = 0`；控制台错误 0。桌面出现 2 条 SSE `/events` requestfailed（导航切换时中断，属既有会话流行为，不影响按钮/下载），已在结果中如实列出。
- 窄屏 390×844：卷头署名弹窗可完整操作，Word 生成下载成功，溢 0，控制台错误 0，失败请求 0。
- 截图：`browser/1440-author-*.png`、`browser/1440-*-done.png`、`browser/1440-readonly.png`、`browser/390-*.png`。
- 落盘：`browser/1440-custom.docx`、`1440-blank.docx`、`1440-source.docx`、`390-custom.docx`。

### 4.2 WPS 实际打开

- 打开网页新下载的 `wps/wps-verified-source.docx`（sha256 `3063e3cd…`，与浏览器下载一致），WPS 无修复/兼容提示。
- 可见核对：卷头两行标题、`命题人：陆良一中陈艳文`、综合说明、选择题 1–20 完整；卷头/页脚裁剪 `wps/wps-header-author.png`、`wps/wps-footer-pages-1-2.png`。
- 页脚：WPS 计算 `= NUMPAGES*2`，显示第 1/2 页 共 6 页（物理 3 页 × 双栏）；窗口下半可见第 3/4 页页脚与第 21–24 题顶部（`wps/wps-page3-top.png`）。
- 本机未授予辅助功能权限（`osascript`/Quartz 发送按键与滚动均被拒绝），无法自动滚动；按方案 R4.2 请用户手动把 WPS 滚动到文档末尾后由本会话截图核对（用户 2026-11-14 20:31/20:32 两次确认）。末页证据 `wps/wps-user-page3-bottom.png`、`wps/wps-page3-q26-27-footer-full.png`、`wps/wps-footer-pages-5-6.png`：
  - 第 26 题（8分，含 (1)(2) 小问）与第 27 题（12分，含 (1)(2)(3) 小问、作答区）完整可见；
  - 页脚显示“数学试题卷 第5页 共6页”“第6页 共6页”，与物理 3 页 × 双栏一致；截图顶部同时可见第 3/4 页页脚，故三张物理页（逻辑 1–6 页）均在 WPS 实际打开状态下可见。
- WPS 全页核对结论：PASS（用户协助翻页，非自动滚动）；LibreOffice 页图仅作排版抽查（`offline/page-1..4.png`），不作为 WPS 结论。

### 4.3 Word-only 边界保持

- 仍不转 PDF、不做 AI 视觉复核、不进入采用/定稿门禁；quality 保持 `REVIEW + checks_id=word_only`，`visual_review.status=REVIEW`，`can_continue=false`。
- 无分值初稿与正文“满分100分”的冲突仍以 warning 显式保留（`当前内容仍含已定满分说明…`），未后台改题内容，也未签收为全卷一致。

## 5. 测试与门禁

| 组 | 命令 | 结果 |
| --- | --- | --- |
| 返修回归（安全/格式/署名/new策略/worker） | `unittest tests.test_word_inplace_safety tests.test_word_inplace_format tests.test_word_inplace_author tests.test_word_inplace tests.test_layout_word_only tests.test_draft_exact_fonts -v` | 39 项：38 通过，1 项为既有基线失败 `test_word_artifact_saves_even_when_pdf_font_check_fails`（artifact-job mock 契约，未删除、未放宽） |
| 定向回归（版式/绑定/质量/空白/采用/字体） | 13 套件合并运行 | 68 项：67 通过；`test_source_fonts` 合并运行时 1 项既有隔离失败（单独运行 5/5 通过） |
| 前端测试 | `node --test tests/frontend_word_inplace_preview.test.mjs tests/frontend_word_inplace_author.test.mjs` | 8/8 通过 |
| 前端构建 | `npm run build --prefix apps/web` | 通过 |
| 200 行门禁 | `tools/check_code_lines.py` | 0 文件超限 |
| 记录门禁 | `bug_memory check` / `project_memory check` / `finish --task DEV-25` | 见第 6 节 |

## 6. 记录、同步与剩余限制

- Bug：`BUG-20261114-017`、`BUG-20261114-018` 新增并 FIXED；`BUG-20261114-016` 追加 R3 事件与文件清单（状态保持 FIXED，不删历史）。检索回执 `bug-search.json`。
- 交接：`progress/handoffs/DEV-25--word-inplace-repair-20261114.yaml`（completed/pending/decisions/failed_approaches/evidence_refs）。
- 账本：`progress/work.yaml` DEV-25 增加 bug_ids、review 摘要、evidence_refs；`progress/current.md` 由 `status --write` 重生成；`project_memory check`、`bug_memory check`、`finish` 结果见 `tests/` 日志（只读记录检查，不等于产品验收）。
- Notion：本会话无 Notion MCP 连接，总览/明细与 Bug 卡未同步，待连接后按稳定编号回读更新。
- 剩余限制：
  1. WPS 全页已由用户协助翻页后截图核对通过；本机未授权辅助功能，无法自动滚动，后续如需自动化需授予权限或用 CUA 插件。
  2. 题量变化/共享材料/跨分节仍 UNSUPPORTED（本轮未扩展），交付口径为“同题量受限结构 Word 首版”。
  3. 服务端身份体系未建立，署名 API 仅本机教师可达；只读由前端视图控制。
  4. 定稿/采用、PDF 生成与逐页 AI 复核、PDF 页面一致性不在本轮范围。
  5. R2 复杂表格列宽/单元格边距未逐项继承验证；当前只保证角色段落/run 属性与选项表生成，复杂容器仍明确拒绝。
