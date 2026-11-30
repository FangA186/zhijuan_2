# 页眉页脚答案遗漏补修验收报告（DEV-25 / 2026-11-14）

依据 `docs/handoffs/2026-11-14-word-header-footer-safety-repair.md`。本轮只修页眉页脚审计及其直接调用链；继续 Word-only，无 PDF/模型/计费；保留上一轮署名前缀与局部格式继承。仓库 main `5dca92db…`，改动未提交未推送，前两轮报告与证据未覆盖。

## 1. 修前复现（先复现再改）

方案第 5 节脚本原样运行，页脚写入 `Answers: 1.A 2.B 3.C` 后调用真实 `build_inplace_word`：

```
REVIEW [] True
```

即：生成成功、quality 无问题，且新 DOCX 的 `word/footer1.xml` 完整包含答案。证据：`before/repro-output.txt`、`before/P1-english-footer-leak.docx`。根因确认：原 `safety.py::_visible_tokens` 只提取汉字，`_audit_part` 对非中文字符不校验，`package.py` 原样保留页脚，正文质量检查无法弥补。Bug 检索命中同根因记录 `BUG-20261114-017`（98 条匹配，检索记录 `bug-search.json`），沿用原 ID 追加 REOPENED 与复修事件。

## 2. 修复后复现

同一脚本现在在编译/返回前阻断，且给出 part 与段落位置、不抄完整答案：

```
BLOCKED InplaceUnsupported word/footer1.xml 第0段：页眉页脚含未知可显示文字：Answers:1.…
```

证据 `after/repro-after.txt`。

## 3. 实现（语言无关、结构完整、双端复验）

- **实际引用部件清单**：新增 `header_footer.py` + `header_footer_fields.py`，从每个 `sectPr` 的 header/footerReference 经 document rels 解析目标，覆盖默认/首页/奇偶页与多 section 共享 part；引用缺关系、目标缺失、类型不一致直接阻断。仅实际引用部件进入审计；源中未引用 part 不打包（最终包验证缺席）。
- **完整可显示内容**：按段落文档顺序状态机处理 `w:t`、tab、br、简单域（`fldSimple@instr`）、复杂域（begin/separate/end、instrText、嵌套域）、域缓存（w:t 与 instrText 两种载体）；拆成多个 run 的答案先合并再判定。域结构不平衡、指令位置异常、未闭合均阻断。
- **允许规则（白名单而非关键词黑名单）**：标题与当前可信标题/后缀做完整匹配（删除空白后整段匹配，不做 `token in title` 子串放行）；页面框架只接受：中文 `第…页 共…页`、英文 `Page … of …`、静态页码数字仅限框架位置、页码域只允许 `PAGE/NUMPAGES` 与双栏 `=*2 / =*2-1` 公式；域缓存必须是数字/空白。静态英文页码数字仅在 `Page … of …` 框架位置、且标题完整匹配时支持；中文卷使用英文页脚会因标题不匹配阻断并明确提示（见第 7 节 P2 更正）。
- **对象与其他载体**：图片/DrawingML/文本框/VML/符号/嵌入对象直接 UNSUPPORTED（不会因无 w:t 而视为安全）；隐藏字/修订/批注沿用原拒绝边界。
- **失败状态**：编译期审计 + `plan.header_footer` 记录部件/标题/审计版本；`package.py` 打包、`page_fields.py` 改写后，`quality.py` 对**最终输出**再次执行同等审计并校验部件集合/哈希；任一失败抛错，`build_inplace_word` 不返回、worker 不 `store.save`，无新可下载文件。公开错误只给 part、段落与 ≤10 字符摘录，不抄完整旧答案。renderer 升级 `word-inplace-v1.20261114.6`，旧产物不追改。
- 保留：合法中文标题 + 双栏嵌套 PAGE/NUMPAGES 页码（WPS 无“未定义的书签”）、合法英文标题 + 域页码、新题正文合法含 Answers 不误拒；Word-only 的视觉待核对 REVIEW 语义、无 PDF/模型路径、采用/定稿门禁不变。

## 4. 回归矩阵（16 项页眉页脚用例 + 既有 39 项）

`tests/test_word_inplace_header_footer.py` 全部通过：

| 用例 | 结果 |
| --- | --- |
| 页脚 `Answers: 1.A 2.B 3.C` | 阻断，无学生文件，reason 含 part/段落，不含完整答案 |
| 页眉 `1.A 2.B 3.C`（无关键词） | 阻断，证明非关键词封堵 |
| 答案拆多 run、中英混合 | 合并后阻断 |
| 合法页码框架后追加字母 `Ans` | 阻断 |
| 首页/奇偶页 footer 分别含答案 | 均阻断（实际引用解析覆盖） |
| PAGE 域缓存含答案（w:t 载体） | 阻断 |
| PAGE/嵌套域缓存含答案（instrText 载体） | 阻断 |
| 页脚图片 | 明确 UNSUPPORTED，不因无 w:t 放行 |
| 打包后注入未知页脚文字 | 最终输出审计拒绝（非仅编译检查） |
| 未引用页脚含答案 | 不进入计划/不打包；输出包无该 part |
| 合法中文双栏嵌套 PAGE/NUMPAGES 页脚 | 通过，输出含 PAGE/NUMPAGES |
| 合法静态中文页码 | 通过 |
| 静态英文页码 + 正确英文标题 | 通过（audit 单位级）；中文卷英文页脚因标题不匹配阻断（见第 7 节） |
| 合法英文标题 + PAGE/NUMPAGES 域页码 | 通过（audit 单位级） |
| 新题正文合法含 Answers | 不误拒，正常生成 |
| Worker 遇英文页脚泄漏 | FAILED，`store.saved == []`，错误含页脚 |

回归运行：`unittest tests.test_word_inplace_safety tests.test_word_inplace_format tests.test_word_inplace_author tests.test_word_inplace tests.test_layout_word_only tests.test_word_inplace_header_footer tests.test_draft_exact_fonts` → 55 项，54 通过、1 项既有基线失败（`test_word_artifact_saves_even_when_pdf_font_check_fails`，未改）。定向 14 套件 85 项，84 通过、1 项既有隔离失败（`test_source_fonts` 单独 5/5 通过）。200 行门禁 0 超限。日志：`regression-after.log`、`targeted-regression.log`。

## 5. 正常样卷网页 / WPS 验证

- 真实会话 `4058bcab…` 教师角色、桌面 1440，网页「打印预览 → Word 预览」实际生成并下载 `browser/normal-sample-web.docx`：17297 字节，sha256 `3063e3cd…`，与服务端 `candidate_sha256` **一致**（`browser/normal-sample.json`，`sha_matches=true`）；job COMPLETED / format word / quality REVIEW + `checks_id=word_only`；溢出 0、控制台错误 0。署名沿用分支仍显示 `命题人：陆良一中陈艳文`。
- WPS 实际打开同一新下载文件（本轮新证据）：卷头、署名、`第1页 共6页 / 第2页 共6页` 双栏页码正常（`wps/wps-normal-open-page1.png`、`wps-normal-header-author.png`、`wps-normal-footer-pages-1-2.png`）；末页由用户滚动到文档末尾后由本会话截图核对：第 26、27 题完整，页脚 `数学试题卷 第5页 共6页 / 第6页 共6页`（`wps/wps-normal-page3-bottom.png`、`wps-normal-page3-q27-footer.png`、`wps-normal-footer-pages-5-6.png`）。
- 该下载 hash 与本轮上轮 WPS 已核对产物相同（同一字节内容），本轮仍重新打开新文件取证，不以旧截图直接替代。
- 未做：PDF 转换、AI 视觉复核、采用/定稿、题量变化/共享材料/跨分节、复杂表格列边距、服务端身份体系；均未实测，不称完成。

## 6. 记录

- Bug：`BUG-20261114-017` 追加 REOPENED + RE-FIXED 事件与验证/证据（不删原修复）；Bob 检索记录 `bug-search.json`。
- 交接 `progress/handoffs/DEV-25--word-header-footer-safety-20261114.yaml`；账本 DEV-25 与 `progress/current.md` 更新；`bug_memory check`、`project_memory check`、`finish` 见日志。Notion 无 MCP，待同步。
- 决策补充：`docs/decisions/2026-11-14-word-in-place-replacement.md` 追加页眉页脚审计升级段。

## 7. 独立复核补修（2026-11-14 晚间，P1/P2）

外部复核指出两处遗留，已先复现、再改测试与实现，证据在 `followup/`：

### P1 考试说明保留规则过宽，可夹带答案

- 复现：向合成原卷大题标题后插入 `请将答案1.A 2.B 3.C填涂在答题卡上`，修前生成成功、quality `REVIEW []`，新 Word 原样保留该行（`followup/repro-before.txt`、`followup/P1-instruction-leak.docx`）。根因是上一版 `instruction` 规则允许“请将答案”与“答题卡”之间最多 30 个任意字符。
- 修复：`safety.py` 不再使用区间通配，改为“前缀 + 允许动词 + 允许目标 + 可选上 + 可选句末标点”的显式正则（`请将答案/请把答案/答案请` × `填涂在/填写在/写在/填在/涂在` × `答题卡/答题纸`），中间不得插入任何文字；保留区未知内容错误摘录缩短为 12 字符 + 省略号，公开错误不抄完整答案。
- 修后同一复现 `BLOCKED InplaceUnsupported 无法确定归属…`（`followup/repro-after.txt`）；合法 `请将答案填涂在答题卡上。`、`请把答案写在答题纸上。` 仍保留。
- 新增回归 3 项：夹带答案说明阻断、夹带额外文字说明阻断、合法变体保留。

### P2 “静态英文页码不支持”结论与实现/测试不一致

- 复核指出：当标题白名单正确设为 `Math Test` 时，`Math Test Page 1 of 2` 实际能通过审计；旧测试用中文夹具失败，实际原因是英文标题不匹配，不能证明“静态英文页码不支持”。
- 决策与对齐：**静态英文页码数字在 `Page … of …` 已验证框架位置、且页眉页脚标题与当前标题完整匹配时支持**（与中文 `第…页 共…页` 静态框架同理，数字仅限框架位置）。整卷构建时如中文卷使用英文页脚，会因标题不匹配阻断，错误改为“英文页码标题与当前标题不匹配”，不再声称“静态英文页码不受支持”。
- 测试对齐：`test_static_english_page_numbers_pass_with_matching_title`（正确标题下 audit 通过）、`test_english_footer_in_chinese_paper_is_blocked_for_title_mismatch`（中文卷英文页脚阻断且原因指向标题）；上一版“明确阻断”用例已替换，报告同步更正。
- 未做：整卷构建级英文标题通过不在本轮范围（`audit_header_footer_bytes` 单位级已验证）；未伪造整卷英文标题通过。

### 补修后回归

- 6 套件：59 项，58 通过；既有基线失败 `test_word_artifact_saves_even_when_pdf_font_check_fails` 未改。
- 定向 14 套件：89 项，88 通过；既有 `test_source_fonts` 合并隔离失败（单独 5/5）。
- 200 行门禁 0 超限（测试文件回落到 193 行）。
- 真实九数样卷离线重建仍为 REVIEW、docx sha256 `3f794279…`（与补修前同字节，说明本次只收紧审计未改产物）；网页/WPS 证据见第 5 节，产物字节未变故未重复翻页；不声称本轮重新做了 WPS 全页取证。

### 记录

`BUG-20261114-019`（考试说明 allowlist 过宽夹带答案）、`BUG-20261114-020`（静态英文页码结论与实现/测试不一致）已登记；`BUG-20261114-017` 追加补修事件。报告第 3、4 节相关表述已按 P2 结论更正。
