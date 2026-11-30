# 变更影响记录：页眉页脚答案遗漏补修（DEV-25 / BUG-20261114-017）

实际分支、HEAD、未提交修改：main，`5dca92db…`；本轮改动未提交、未推送；保留全部既有未提交修改与前两轮报告/证据。任务 DEV-25。

本次要改变的用戶行为：源 Word 页眉页脚中的未知内容（含纯英文/字母数字答案、拆 run 混合、页码后追加字母、页眉首页/奇偶页变体、域缓存答案、图片/文本框/符号等）不再原样进入可下载学生 Word，而是明确阻断并给出部件/段落位置；合法当前标题、合法中文/英文页码框架与双栏 PAGE/NUMPAGES 域继续保留；失败不保存新学生文件。

明确不改变：Word-only 无 PDF/模型、视觉待核对 REVIEW 语义、采用/定稿门禁；题量变化/共享材料/跨分节仍 UNSUPPORTED；署名前缀与局部格式继承；正文旧答案清理规则。

## 实际影响

- 直接修改/新增：`services/draft_first/word_inplace/header_footer.py`（新，部件引用与最终审计）、`header_footer_fields.py`（新，文本/域/缓存状态机与骨架白名单）、`compile.py`（接入审计、只保留实际引用部件、renderer `.6`、`plan.header_footer`）、`quality.py`（打包后最终输出复验、部件集合/hash 校验）、`contracts/word-inplace-v1.schema.json`（header_footer 字段）；测试 `tests/test_word_inplace_header_footer.py`（16 项）、`tests/word_inplace_header_footer_helpers.py`。
- 调用方/共享 schema：`plan.header_footer` 成为 Word-only 计划的一部分；旧计划（renderer `.5`）不复用；无数据库迁移，无新接口。
- 模型/Skill/权限/成本：不变（无模型、无 PDF、无网络）。
- 应保持回归：上一轮 R1/R2/R3、空白作答契约、署名三分支、局部格式继承、Word-only 门禁与 worker 失败无保存。

## 验证计划与执行结果

| 组/用例 | 为什么跑 | 实际命令 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 修前复现 | 证明英文页脚泄漏真实 | 方案第 5 节脚本 | `REVIEW [] True`，`word/footer1.xml` 含答案 | `before/repro-output.txt`、`before/P1-english-footer-leak.docx` |
| 修后复现 | 证明同一入口阻断 | 同上脚本 | `BLOCKED InplaceUnsupported word/footer1.xml 第0段…` | `after/repro-after.txt` |
| 页眉页脚矩阵 | 语言无关/结构完整/对象/输出复验/worker | `unittest tests.test_word_inplace_header_footer` | 16/16 PASS | `regression-after.log` |
| 既有回归 | 安全/格式/署名/策略/worker/字体 | 7 套件合并 | 54/55；1 项既有基线失败未改 | `regression-after.log` |
| 定向回归 | 版式/绑定/质量/空白/采用/字体 | 14 套件合并 | 84/85；1 项既有隔离失败（单独 5/5） | `targeted-regression.log` |
| 真实网页下载 | 正常样卷端到端 | Playwright Chromium 教师 1440，打印预览→Word 下载 | 17297B，sha256 `3063e3cd…`，=服务端候选；溢出 0；控制台 0 | `browser/normal-sample.json`、`normal-sample-web.png` |
| WPS 打开 | 新下载文件页眉页脚/署名/末页 | WPS Office 打开 `normal-sample-web.docx`；用户滚到文档末尾 | 第1/2页共6页、第5/6页共6页、署名正常；第26/27题完整 | `wps/wps-normal-*.png` |
| 200 行门禁 | 代码结构 | `tools/check_code_lines.py` | 0 超限 | 运行输出 |

## 决策与恢复

批准变更记录：用户 2026-11-14 指示实施该补修方案（“先复现英文页脚答案泄漏，再完善完整文本、字段及最终输出检查，不能只添加 Answers 关键词。未知内容须阻断学生文件导出，失败不得保存新文件；保留合法标题和双栏页码”）。决策补充见 `docs/decisions/2026-11-14-word-in-place-replacement.md` 页眉页脚审计升级段。

恢复步骤/不可逆影响：回滚代码即恢复旧审计（英文页脚可再泄漏），旧产物不受影响；新计划因 renderer `.6` 与 `plan.header_footer` 不被旧代码复用；未删除历史证据/候选。安全规则维护者不自行签收。

尚未确认的风险和下一动作：PDF/AI 复核、定稿采用、复杂表格列边距、身份体系、Notion 同步未做；若真实卷使用静态英文页码会被明确阻断（已报告，不冒称兼容）。
