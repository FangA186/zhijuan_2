# 给外部复核方（GPT）的验收总结报告

生成时间：2026-11-14（Asia/Shanghai）。仓库：`/Users/fangzengxing/zhijuan_spec_v1_4`，分支 main，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`（未提交、未推送；1900+ 项既有未提交修改全部保留）。

用途：把 2026-11-14 的三轮 Word 原位换题工作合并成一份可独立核对的验收摘要。详细证据仍在各轮 `acceptance-runs/` 目录，本报告只汇总“声称了什么、证据在哪、如何复核、哪些没有做”。

## 0. 一句话结论

Word-only 原位换题首版已完成两轮返修（旧答案泄漏、局部格式丢失、命题人闭环、WPS 验证）与一轮页眉页脚补修（语言无关完整审计 + 最终输出复验）。合成/真实样卷回归通过，真实网页下载与 WPS 打开已实测；仍不包含 PDF、AI 逐页视觉复核、采用/定稿、题量变化/共享材料/跨分节扩展，服务端身份体系与 Notion 同步未完成。

## 1. 工作范围与边界

- 策略：`word_inplace_v1`（Word 原位替换），renderer 最终版本 `word-inplace-v1.20261114.6`。
- 只做 Word：不调用模型、不生成 PDF、不做 AI 视觉复核；quality 固定 `REVIEW` + `checks_id=word_only`，不进入采用/定稿。
- 支持范围：同题量的受限结构参考 Word（题目数量/共享材料/跨分节变化仍 UNSUPPORTED）。
- 真实验收会话：`4058bcab-da02-5c69-81f9-35cd8015309c`（27 题、3 大题）；原卷 sha256 `52300c6f84d36cc751bb8619a34a5ce33a61ec7a8b23927daeb17381caf5c856`。

## 2. 三轮缺陷与修复

| 轮次 | 缺陷（均先复现后修） | 修前证据 | 修复要点 | 轮次报告 |
| --- | --- | --- | --- | --- |
| 首版返修 R1 | 保留区旧答案（`参考答案：第一题A…此为旧卷私有答案`）原样生成可下载学生 Word | `REVIEW [] True`（`acceptance-runs/word-inplace-repair-20261114/before/repro-output.txt`） | 保留区具名分类 blank/rule/label/instruction；明确答案受信剔除 remove；未知可见文字 UNSUPPORTED；页眉页脚/批注/修订/隐藏字/文本框/对象拒绝；quality 不再全量放行保留区文字；worker 失败不保存 | `word-inplace-repair-20261114/report.md` |
| 首版返修 R2 | 替换位置正确但原题局部段落/run 格式丢失（18pt/30pt/20pt → None） | `None None [None]`（同目录 `before/repro-output.txt`、`before/R2-format.docx`） | 按题目范围提取 stem/option/subquestion/answer/image 角色原型并清洗；优先级 用户显式 > 当前语义 > 原题角色 > 默认；编号不重复；作答留白不压缩 | 同上 |
| 首版返修 R3 | 命题人只有占位，无用户可操作闭环 | 真实页面仅显示占位 | 网页「卷头署名」入口（沿用原卷/自定义/留空）；受信 API 保存并校验；冻结 spec/plan/hash/`header_revision`；署名变化旧 Word 过期；刷新保留；只读禁用；来源续用绑定来源 sha256 | 同上 |
| 复核补修 P1/P2 | 考试说明允许规则过宽可夹带答案；“静态英文页码不支持”结论与实现/测试不一致 | `word-header-footer-safety-20261114/followup/repro-before.txt` | 说明改显式白名单（夹带即阻断、摘录≤12字符）；英文 `Page…of…` 静态页码在标题完整匹配时支持，修正提示/测试/报告；新增 BUG-019/020 | 同上第 7 节 |
| 页眉页脚补修 R5 | 页脚 `Answers: 1.A 2.B 3.C` 原样进入可下载 Word（审计只提取汉字） | `REVIEW [] True`（`word-header-footer-safety-20261114/before/repro-output.txt`） | 实际引用部件全覆盖（默认/首页/奇偶页/共享）；完整文本/制表/换行/简单域/复杂域/缓存（w:t 与 instrText）状态机；标题完整匹配 + 中英文页码框架 + 双栏 PAGE/NUMPAGES 公式白名单；图片/文本框/符号/嵌入对象 UNSUPPORTED；打包后最终输出再次审计；失败不保存 | `word-header-footer-safety-20261114/report.md` |

补充记录：`BUG-20261114-016`（卷头/署名）、`BUG-20261114-017`（旧答案，含 REOPENED/RE-FIXED）、`BUG-20261114-018`（局部格式）。

## 3. 关键产物与哈希

| 产物 | 路径 | sha256 |
| --- | --- | --- |
| 修前 R1 泄漏文件 | `acceptance-runs/word-inplace-repair-20261114/before/R1-leak.docx` | `927b36478ffd6bbb890a30ba017814dc927be0f7f1ab41e773d33d7e814920d1` |
| 修前 R2 格式丢失文件 | 同目录 `before/R2-format.docx` | `71be47cd8b707478ac3d59fd15d7d1d6d9efa385e758ce713daf135cb57a0f9f` |
| 网页下载 · 自定义署名 | `word-inplace-repair-20261114/browser/1440-custom.docx` | `8d625ec0525786e3cf7d1664fe69a7ff21ffac1522c285908913d7fbc1596d01` |
| 网页下载 · 留空 | `.../browser/1440-blank.docx` | `3f7942793f4c552708ea65802acfce73cc0927457c1cb661e2920c2255e09a9f` |
| 网页下载 · 沿用原卷（同时是 WPS 全页已核对文件） | `.../browser/1440-source.docx`、`word-inplace-repair-20261114/wps/wps-verified-source.docx` | `3063e3cd89ad62e57ae15042d2a15390fcc863aa90bcf8120e55362953c7013b` |
| 页眉页脚补修后网页下载 | `word-header-footer-safety-20261114/browser/normal-sample-web.docx` | `3063e3cd89ad62e57ae15042d2a15390fcc863aa90bcf8120e55362953c7013b`（与上行同一字节） |

说明：两个下载文件哈希相同是因为内容（内容版本、署名、格式）相同且 ZIP 确定性；页眉页脚审计只改变校验，不改变字节。

## 4. 测试与门禁（真实日志）

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| 返修回归（安全/格式/署名/策略/worker/字体） | `unittest tests.test_word_inplace_safety tests.test_word_inplace_format tests.test_word_inplace_author tests.test_word_inplace tests.test_layout_word_only tests.test_draft_exact_fonts` | 39 项，38 通过；1 项既有基线失败 | `word-inplace-repair-20261114/regression-after.log` |
| 返修定向回归 | 13 套件合并 | 68 项，67 通过；1 项既有隔离失败 | `word-inplace-repair-20261114/targeted-regression.log` |
| 页眉页脚回归 | 上述 6 套件 + `test_word_inplace_header_footer` | 55 项，54 通过；1 项既有基线失败 | `word-header-footer-safety-20261114/regression-after.log` |
| 页眉页脚定向回归 | 14 套件合并 | 85 项，84 通过；1 项既有隔离失败 | `word-header-footer-safety-20261114/targeted-regression.log` |
| P1/P2 复核补修回归 | 6 套件 / 14 套件 | 59 项 58 通过 / 89 项 88 通过（同两项既有失败） | `word-header-footer-safety-20261114/followup/regression-after-fix.log`、`targeted-regression-after-fix.log` |
| 前端 | `node --test tests/frontend_word_inplace_preview.test.mjs tests/frontend_word_inplace_author.test.mjs`；`npm run build --prefix apps/web` | 8/8 通过；build 通过 | `word-inplace-repair-20261114/frontend-tests.log`、`frontend-build.log` |
| 单文件 200 行 | `tools/check_code_lines.py` | 0 超限 | 各轮 `code-lines.log` |
| 记录门禁 | `bug_memory check`、`project_memory check`、`project_memory finish --task DEV-25` | PASS | 各轮 `finish.log` |

两项既有失败必须先核对定义，不属于本轮引入：`test_word_artifact_saves_even_when_pdf_font_check_fails`（既有 artifact-job mock 契约，未删除未放宽）；`test_source_fonts::test_missing_font_directories…`（合并运行隔离问题，单独运行 5/5 通过）。

## 5. 真实页面与 WPS（已实测）

- 浏览器：Playwright Chromium，教师角色桌面 1440×900 与窄屏 390×844。操作：编辑 → 卷头署名 → 三分支保存 → 打印预览 → Word 生成 → 下载。结果：三分支卷头分别为 `命题人：陆良一中陈艳文` / `命题人：陆良一中 陈燕文` / `命题人：________`，下载哈希均与服务端候选一致；刷新保留；只读角色（审核员）按钮禁用并显示原因；溢出 0；控制台 0（桌面 2 条 SSE `/events` requestfailed 属导航中断，已如实记录）。证据 `word-inplace-repair-20261114/browser/author-acceptance.json` 与截图。
- 页眉页脚补修轮：真实网页再生成下载，哈希 `3063e3cd…` = 服务端候选；WPS 打开新下载文件核对署名、`第1页/第2页 共6页`、用户滚到文档末尾后核对第 26/27 题与 `第5页/第6页 共6页`。证据 `word-header-footer-safety-20261114/wps/`；该文件与上一轮 WPS 已全页核对文件字节相同，但本轮重新打开取证，未直接用旧截图替代。
- 本机未授权辅助功能（osascript/Quartz 发送按键被拒），WPS 翻页由用户手动完成并在对话中确认。

## 6. 明确未做 / 不可声称

1. PDF 生成、字体/分页一致性、逐页 AI 视觉复核未做；因此不能声称 PDF PASS。
2. 采用/定稿流程未放开；quality 只是机械 REVIEW，不等于题目正确或视觉合格。
3. 题量变化、共享材料、跨分节、复杂表格列宽/单元格边距未扩展，相关结构仍 UNSUPPORTED。
4. 服务端身份体系未建立（FEAT-AUTH 仍 NOT_STARTED），署名 API 仅本机教师可达，只读由前端视图控制。
5. Notion 总览/任务/Bug 明细未同步（本会话无 MCP）。
6. 英文静态页码在 `Page … of …` 框架且标题完整匹配时支持（audit 单位级）；整卷英文标题构建未实测，不冒充通过；中文卷使用英文页脚会按标题不匹配阻断。
7. 浏览器/WPS 证据绑定上文哈希的文件；改 renderer 后再交付需重新取证。

## 7. 复核者核对清单（可勾选）

- [ ] 修前复现可重现：`word-inplace-repair-20261114/before/repro-output.txt`（R1）、同目录 `before/R2-format.docx` 直接打开可见格式丢失；`word-header-footer-safety-20261114/before/repro-output.txt`（英文页脚泄漏）。
- [ ] 修后同一入口阻断：`word-header-footer-safety-20261114/after/repro-after.txt` 含 `word/footer1.xml 第0段`。
- [ ] 页眉页脚矩阵 16 项无“成功或失败都算通过”的模糊断言：`tests/test_word_inplace_header_footer.py` 逐条断言明确结果。
- [ ] 打包后注入未知页脚会被最终输出审计拒绝（非仅编译期）：`BlockedContent.test_output_tampering_is_caught_after_packing`。
- [ ] Worker 失败无新文件：`test_worker_blocks_english_footer_without_saving`（`store.saved == []`）。
- [ ] 合法标题与双栏 PAGE/NUMPAGES 页码仍通过：`test_real_dual_column_formula_footer_passes`；真实样卷 WPS 页脚截图。
- [ ] 署名/格式继承未回归：`tests/test_word_inplace_author.py`、`tests/test_word_inplace_format.py` 全绿。
- [ ] 下载哈希与服务端候选一致：`browser/normal-sample.json`（`sha_matches=true`）。
- [ ] 既有失败未被删除或放宽：检查 `test_draft_exact_fonts.py` 该用例仍在且失败定义未改。
- [ ] P1 夹带答案的“考试说明”被阻断：`test_instruction_with_embedded_answers_is_blocked`；合法说明仍保留。
- [ ] P2 英文静态页码：正确标题下 audit 通过、中文卷英文页脚按标题不匹配阻断（报告第 7 节已更正）。
- [ ] 报告未伪造进度/用量：所有“PASS”均指向本地日志路径；未称 Notion 已同步、未称 PDF/AI 已通过。

## 8. 复现命令（仓库根）

```bash
# 页眉页脚：修前/修后最小复现（修前 REVIEW [] True；修后 BLOCKED …）
ZHIJUAN_SKIP_DOTENV=1 .venv/bin/python - <<'PY'
from io import BytesIO
from zipfile import ZipFile
from docx import Document
from tests.word_inplace_fixtures import source_docx, content, spec
from services.draft_first.word_inplace import build_inplace_word
document = Document(BytesIO(source_docx()))
document.sections[0].footer.paragraphs[0].text = 'Answers: 1.A 2.B 3.C'
buffer = BytesIO(); document.save(buffer)
result = build_inplace_word(buffer.getvalue(), content(), spec())
with ZipFile(BytesIO(result['docx'])) as package:
    leaked = any(b'Answers: 1.A 2.B 3.C' in package.read(n) for n in package.namelist()
                 if n.startswith('word/footer') and n.endswith('.xml'))
print(result['quality']['status'], result['quality']['issues'], leaked)
PY

# 页眉页脚/安全/署名/格式回归
.venv/bin/python -m unittest tests.test_word_inplace_header_footer tests.test_word_inplace_safety \
  tests.test_word_inplace_format tests.test_word_inplace_author tests.test_word_inplace \
  tests.test_layout_word_only -v

# 真实样卷离线重建（无网络/模型/PDF）
ZHIJUAN_SKIP_DOTENV=1 .venv/bin/python - <<'PY'
import json
from hashlib import sha256
from services.draft_first.word_inplace import build_inplace_word
source = open('/Users/fangzengxing/Desktop/九年级数学试卷.docx','rb').read()
content = json.load(open('acceptance-runs/word-inplace-20261114/fixtures/content.json'))
spec = json.load(open('acceptance-runs/word-inplace-20261114/fixtures/spec.json'))
result = build_inplace_word(source, content, spec)
print(result['quality']['status'], result['plan']['header_footer'], sha256(result['docx']).hexdigest())
PY
```

## 9. 证据索引

- 首版：`acceptance-runs/word-inplace-20261114/report.md`
- 返修 R1–R4：`acceptance-runs/word-inplace-repair-20261114/report.md`、`change-impact.md`
- 页眉页脚补修：`acceptance-runs/word-header-footer-safety-20261114/report.md`、`change-impact.md`
- 本总结：`acceptance-runs/gpt-acceptance-summary-20261114/report.md`
- 决策：`docs/decisions/2026-11-14-word-in-place-replacement.md`
- 交接：`progress/handoffs/DEV-25--word-inplace-repair-20261114.yaml`、`progress/handoffs/DEV-25--word-header-footer-safety-20261114.yaml`
- Bug：`progress/bugs/BUG-20261114-016.yaml`、`-017.yaml`、`-018.yaml`


## 10. 复核补修（2026-11-14 晚）

外部复核又发现两处，已先复现、改测试、再修复，详见 `word-header-footer-safety-20261114/report.md` 第 7 节与 `followup/`：
- **P1** 保留区考试说明原正则允许前缀与“答题卡”间任意字符，`请将答案1.A 2.B 3.C填涂在答题卡上` 被原样保留（修前 `REVIEW []`）；改为显式白名单后阻断，合法说明保留，公开摘录≤12字符。Bug `BUG-20261114-019`。
- **P2** 报告/测试声称“静态英文页码不支持”，但标题设为 `Math Test` 时 audit 实际放行；旧测试用中文夹具，失败原因是标题不匹配。已决策为“标题完整匹配时支持静态 `Page…of…` 页码”，中文卷英文页脚按标题不匹配阻断，测试/实现/报告三处对齐；整卷英文标题构建未实测。Bug `BUG-20261114-020`。


## 11. 工作台 UI 简化（2026-11-15）

按用户要求：删除顶栏“+ 新建试卷”（点击会回第一步）与右上角身份切换；历史记录只保留右上角一个，六步导航右侧“操作与记录”改用“…”图标（仍可打开处理记录/任务操作）；工作台固定教师视图并清理旧的 reviewer 存储。验证：新增 4 项前端测试、构建、真实浏览器 1440/390（无 +、无角色下拉、历史唯一、旧只读存储刷新后仍 teacher、历史侧栏仍可新建试卷、溢出 0、控制台 0）。报告 `acceptance-runs/workbench-ui-simplify-20261115/report.md`。注意：只读角色入口已从 UI 移除，前几轮角色禁用截图仅属历史记录；服务端身份体系仍未建立。


## 12. 出题页按参考图改造（2026-11-16）

按用户提供目标图改造出题页：出题偏好与“让 AI 给建议”同行右置；AI 建议改为饼图 + 可编辑风格行（名称/占比/逐行删除/添加风格/合计）；新增“具体要求”与“还想怎么调整？+发送”；底部“不限风格/采用建议”，再保留“← 上一步/开始出题 →”；移除旧长摘要、比例说明与“查看与调整建议”弹窗入口。PC 1440 实测：4 个饼图标签、4 行可编辑、合计联动、添加/删除正常，溢出/控制台/失败请求 0，未触发计费动作；新增 3 项前端测试，受影响 9/9、构建、200 行门禁通过；全量前端 37 项既有失败与改造前同数。报告 `acceptance-runs/generation-style-ui-20261116/report.md`。

复核补修（2026-11-16 晚）：出题页饼图标签已修正到对应切片内并保证对比可见（深色切片白字、浅色切片深字），新增扇区高亮/标签放大/行与按钮 hover 过渡，不新增依赖；桌面 hover 复测 `slice opacity=1`、`label scale(1.18)`、行背景变化，受影响 9/9、构建与行数门禁通过。详见 report 复核补修段。
