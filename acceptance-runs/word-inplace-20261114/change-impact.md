# 变更影响记录：原Word原位换题（Word-only）

任务 ID / 功能 ID：DEV-25 / FEAT-REFERENCE-LAYOUT、FEAT-DOCX、FEAT-DRAFT-FIRST（DEV-25 保持 IN_PROGRESS）。

实际分支、HEAD、未提交修改：main，`5dca92dbc0623998aae37f8bffeb4d013e104879`；本次新增/修改均未提交，工作区既有 1900+ 项未提交修改全部保留、未 reset/clean。

本次要改变的用户行为：参考 Word 来源点击“Word 预览”生成学生卷时，不再由旧渲染器清空整卷重建，而是在冻结原 Word 副本内替换旧题；卷头综合说明与命题人字段保留/更新；生成不调用模型、不转 PDF、不做 AI 视觉复核，结果以 REVIEW 标明待 WPS 核对。

本次明确不改变的行为：PDF 生成/字体分页/AI 逐页复核；采用与定稿门禁；答题卡与教师答案排版；内容、答案、评分生成；历史任务与旧 `word_pdf` 结果；frozen 证据不追改。

## 实际影响

- 直接修改的模块与文件：新增 `services/draft_first/word_inplace/`（inventory/numbering/ranges/metadata/values/typography/guard/evidence/compile/render/package/page_fields/quality/errors）、`services/draft_first/layout_word_only.py`、`contracts/word-inplace-v1.schema.json`、`tools/word_inplace_offline.py`；修改 `layout_worker.py`（format 分支）、`repository_layout.py`（format 入输入/哈希、Word-only 跳过复核历史门槛、rebuild 分支）、`layout_state.py`（公开 format/word_only 与 Word 渲染器兼容判定）、`workbench_draft_layout_routes.py`（output_format、授权条件、continue-review 409）；前端 `apiDraftPaper.ts`、`referencePrintPreview.ts`、`DraftPrintPreview.tsx`、`PrintLayoutReview.tsx`、`draftPrintPreview.css`、`types/draftPaper.ts`。
- 调用方、共享 schema、依赖和依赖方：布局任务输入/公开投影增加 `format`；前端打印预览链路改为按格式分流；`contracts/draft-container-binding-v1.schema.json` 与旧 `render_template_docx` 未改语义，仍服务 `word_pdf` 与历史任务；未新增数据库迁移（`generation_jobs.snapshot` 内新增可选键）。
- 新增/删除/重命名路径，脚本未映射内容：新增目录/文件如上；无删除或重命名旧入口。
- 数据迁移、兼容、模型/Skill/工具权限、成本影响：无迁移；旧客户端不传 `output_format` 时默认 `word_pdf` 行为不变；Word-only 不要求 `authorize_model`，不产生模型/视觉费用；PDF 按钮在参考 Word 会话暂不可用（文案说明）。
- 应保持的回归行为及编号：FEAT-REFERENCE-LAYOUT（版式以原件为基准、未知几何阻断、视觉质量另验）、FEAT-DOCX（可编辑 Word、截图不冒充公式）、FEAT-DRAFT-FIRST（无分值初稿、公开投影不含答案）；BUG-20261114-009/010/011/012/013/014/015 的修复保持；BUG-20261026-002 的 native PDF 路径不改。

## 验证计划与执行结果

| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 原位换题单元/契约 | 新策略核心行为、不支持阻断、锚点过期 | `.venv/bin/python -m unittest tests.test_word_inplace tests.test_layout_word_only -v` | 10/10 PASS | `acceptance-runs/word-inplace-20261114/tests/word-inplace.log` |
| Word-only worker 无 PDF/无模型 | 防止隐式 PDF 转换或模型调用 | 同上（patch `pdf_from_docx`/`_build_preview`/`reviewed_layout` 断言零调用） | PASS | 同上 |
| 字体可用性与 Word 可下载 | 缺服务器字体不得阻断 Word | `tests.test_draft_exact_fonts`（重写 1 项） | 4/5 PASS，1 项为既有 artifact mock 失败 | `tests/word-inplace.log` |
| 定向回归（版式/绑定/质量/空白/采用） | 不破坏既有门禁 | 8 个既有套件 | 通过；字体环境 1 项合并运行时既有隔离失败（单独 5/5） | `tests/targeted.log` |
| 前端请求与状态 | 请求带 `output_format=word` 且只认 word_only REVIEW | `node --test tests/frontend_word_inplace_preview.test.mjs` | 5/5 PASS | `tests/frontend-word.log` |
| 前端构建 | 类型与打包 | `npm run build --prefix apps/web` | PASS | `frontend/build.log` |
| 200 行门禁 | AGENTS 代码结构规则 | `.venv/bin/python tools/check_code_lines.py` | 0 超限 | `tests/code-lines.log` |
| 真实浏览器桌面/390 | 入口、按钮、网络、下载、窄屏 | Playwright Chromium 1228，`browser/check_page.py` | POST 202、0 控制台错误、0 溢出、下载哈希一致 | `browser/browser-result.json`、截图 |
| WPS 打开与页码 | Word 实际可用、字段更新 | WPS Office 打开 `wps/wps-verified.docx` | 无修复提示；卷头/命题人/综合说明完整；页脚第1/2页共6页 | `wps/*.png` |

## 决策与恢复

批准变更记录：用户 2026-11-14 明确要求“先完成 Word 原位换题，PDF 暂不处理；完成测试、实际页面及 WPS 验收后交付”；策略选择见 `docs/decisions/2026-11-14-word-in-place-replacement.md`（ACCEPTED，实现选择，非教学/PDF 签收）。

失败后的恢复步骤/不可逆影响：Word-only 任务失败或 UNSUPPORTED 时不自动降级整卷重建，错误信息说明原因，用户可继续使用既有 PDF 全流程；回滚代码后旧 `word_pdf` 路径与历史文件不受影响，新记录因渲染器/策略标识不会被旧 schema 复用；验收中生成的真实任务与文件均为追加记录，不回写历史候选。

尚未确认的风险和下一动作：WPS 仅自动截图可见页（第1、2页与第3页顶部），第3页整页未滚动核对（无 Accessibility 授权）；综合说明页数保持“待核对”；内容仍带“满分100分”文本需评分/内容决定；定稿与 PDF 逐页复核未做；Notion 明细/总览待同步。
