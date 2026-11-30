# 变更影响记录：Word 原位换题首版返修（R1–R4）

任务 ID / 功能 ID：DEV-25 / FEAT-REFERENCE-LAYOUT、FEAT-DOCX、FEAT-DRAFT-FIRST。

实际分支、HEAD、未提交修改：main，`5dca92dbc0623998aae37f8bffeb4d013e104879`；本轮改动均未提交，既有 1900+ 项未提交修改全部保留，未 reset/clean。

本次要改变的用户行为：

1. 原位换题不再默认保留替换范围外的可见文字：明确旧答案按受信规则剔除，未知内容阻断并给出位置；页眉页脚/批注/修订/隐藏字/文本框进入安全边界。
2. 新题继承对应原题的段落与 run 局部格式（题干/选项/小问/答案/图片角色），用户显式格式优先，不同题分别继承。
3. 新增「卷头署名」入口：沿用原卷/自定义/留空，保存后进入冻结计划与 hash，旧 Word 过期；刷新保留，只读禁用。

本次明确不改变的行为：PDF 生成/字体分页/AI 逐页复核；采用/定稿门禁；内容、答案、评分生成；同题量受限结构边界（题量变化/共享材料/跨分节仍 UNSUPPORTED）；历史产物与证据不追改。

## 实际影响

- 直接修改/新增：`services/draft_first/word_inplace/safety.py`（新）、`styles.py`（新）、`guard.py`、`evidence.py`、`compile.py`、`render.py`、`quality.py`、`values.py`；`services/draft_first/paper_header.py`（新）、`repository_paper_header.py`（新）、`repository.py`（聚合）、`repository_jobs.py`（生成继承署名）、`layout_word_only.py`（header_revision 冻结与过期阻断）、`layout_state.py`（公开 header_revision/spec_revision）；`services/api/routes/workbench_paper_header_routes.py`（新）、`services/api/main.py`（注册）；`contracts/word-inplace-v1.schema.json`（styles/form/reason/mode/spec_revision、remove action）；前端 `PaperHeaderPanel.tsx`（新）、`DraftWorkspaceTools.tsx`、`apiDraftPaper.ts`、`useDraftPaper.ts`、`referencePrintPreview.ts`、`types/draftPaper.ts`。
- 调用方/共享 schema：布局任务公开投影新增 `header_revision/spec_revision`；Word 预览复用判断加入 header_revision；新增 `/paper-header` 路由，无数据库迁移，仅 `generation_jobs.snapshot`/`draft_first_sessions.spec` 内字段。
- 模型/Skill/权限/成本：Word-only 仍无模型调用、无 PDF；署名 API 仅本机教师（`local_teacher`），只读由前端视图控制，未新增权限。
- 应保持回归：BUG-20261114-009~015、BUG-20261114-016 首版行为、BUG-20261026-002 native PDF 路径、空白作答契约、采用门禁。

## 验证计划与执行结果

| 组/用例 | 为什么跑 | 实际命令 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 修前失败复现 | 证明缺陷真实 | 方案第 6 节脚本 | R1 `REVIEW [] True`；R2 `None None [None]` | `before/repro-output.txt`、`before/R1-leak.docx`、`before/R2-format.docx` |
| 新增安全回归 | R1 阻断/剔除/载体边界 | `unittest tests.test_word_inplace_safety` | 10/10 PASS | `regression-after.log` |
| 新增格式回归 | R2 局部继承/优先级/编号/留白 | `unittest tests.test_word_inplace_format` | 6/6 PASS | 同上 |
| 新增署名回归 | R3 三分支/来源失效/校验/API 契约/过期阻断 | `unittest tests.test_word_inplace_author tests.test_layout_word_only` | 11/11 PASS | 同上 |
| 既有策略/字体回归 | 不破坏首版与既有失败边界 | `unittest tests.test_word_inplace tests.test_draft_exact_fonts` 等 | 通过；`test_word_artifact_saves_even_when_pdf_font_check_fails` 为既有基线失败，未改 | 同上 |
| 定向回归 | 版式/绑定/质量/空白/采用/字体 | 13 套件合并 | 67/68；`test_source_fonts` 合并运行既有隔离失败（单独 5/5 PASS） | `targeted-regression.log` |
| 前端 | 请求/复用/构建 | `node --test ...preview...author`、`npm run build` | 8/8 PASS、build PASS | `frontend-tests.log`、`frontend-build.log` |
| 真实页面 | 三分支、只读、刷新、桌面/390 | Playwright Chromium，`browser/check_author.py` | 下载哈希=服务端候选；溢出 0；控制台 0；只读禁用原因正确 | `browser/author-acceptance.json`、截图/下载文件 |
| WPS | 实际打开下载 Word | WPS Office 打开 `wps/wps-verified-source.docx`；用户滚动至文档末尾后截图 | 卷头/署名、第1–4页面、第26/27题与末页页脚（第5/6页 共6页）全部核对通过（用户协助翻页） | `wps/*.png` |
| 200 行门禁 | 代码结构 | `tools/check_code_lines.py` | 0 超限 | 运行输出 |

## 决策与恢复

批准变更记录：用户 2026-11-14 交付返修方案并指示“先复现失败并加入回归测试，再修改代码；PDF 暂不处理；保留已有修改和历史证据”；策略补充见 `docs/decisions/2026-11-14-word-in-place-replacement.md` 返修补充段。

恢复步骤/不可逆影响：回滚代码后首版 Word-only 路径恢复旧行为，旧产物不受影响；新计划因 renderer 版本（`word-inplace-v1.20261114.5`）与 plan hash 不会被旧 schema/旧候选复用；署名选择写入 spec，回滚后字段被忽略（`paper_header` 未知字段不参与编译）。未删除任何历史候选/证据。

尚未确认的风险和下一动作：WPS 已由用户协助翻页核对通过（无自动滚动能力）；服务端身份体系未建立；复杂表格列宽/边距未逐项继承；Notion 未同步；PDF/定稿/题量变化扩展未做。
