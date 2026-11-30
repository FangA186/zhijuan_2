# Word 原位换题：页眉页脚答案遗漏补修方案

日期：2026-11-14；项目：`/Users/fangzengxing/zhijuan_spec_v1_4`；任务：DEV-25。
性质：独立复核后的补修交接，尚未实施。本次仅编写方案，不修改产品代码、不重新生成真实试卷。

## 1. 当前结论与范围

上一轮报告：`acceptance-runs/word-inplace-repair-20261114/report.md`。
独立复核：34项后端测试、8项前端测试通过；上轮正文旧答案用例已清除，18pt字号、30pt缩进、20pt段前距已继承；署名设置已接通，WPS末页截图已补齐。

剩余阻断项：页眉页脚审计遗漏非中文内容，英文/字母数字答案仍能进入学生Word。只修此缺口及直接调用链，不推倒已经完成的功能，不扩展题量变化/共享材料/跨分节，不做PDF或计费AI复核。

## 2. 已复现的P1问题

向合成原卷页脚加入 `Answers: 1.A 2.B 3.C`，调用实际 `build_inplace_word`：

- 生成成功，quality为`REVIEW`、`issues=[]`。
- 新DOCX的页脚XML完整包含上述答案。
- 本次补测仅操作内存合成文档，无网络、PDF、模型或真实业务任务。

根因：`services/draft_first/word_inplace/safety.py::_visible_tokens`只提取汉字；`_audit_part`先查中文答案关键词，再检查这些汉字是否属于允许集合。全英文或字母数字内容没有被逐项校验。`package.py`随后正常保留页眉页脚，正文质量检查无法弥补此遗漏。

这是上一轮BUG-20261114-017安全范围未闭环的线索。实施前按Bug记忆检索，核对原记录；若确认同根因扩展，沿用原ID追加REOPENED与复修事件，不删除已有修复证据。

## 3. 修复原则

1. 改为验证完整内容及Word结构，不能只加一个`Answers`或几个英文关键词。
2. 对支持的页眉页脚，每个可显示片段、字段、对象及可达依赖都有明确去向；没有汉字不能成为放行条件。
3. 只保留已确认的当前公开标题/后缀、页码及明确支持的框架。未知内容阻断学生导出并给出part/段落位置，不无声删除、不笼统REVIEW后继续提供文件。
4. 不把所有英文/数字一概禁止。合法英文卷名、页码、空白及已支持框架应通过受约束的结构规则验证。
5. 不把新题正文中的合法“答案”“Answers”字样作为拒绝理由；本次检查针对源页眉页脚和其相关内容，不扩大成整卷关键词黑名单。

## 4. 建议实现步骤

### A. 完整清单与分类

- 在现有`audit_header_footer`中遍历所有实际相关header/footer part，包括首页、奇偶页变体及共享part；按section关系追踪，不只查默认页脚。
- 在段落内按文档顺序读取全部文本run、tab、换行、简单域、复杂域及缓存结果。不得只查每个run或只提取一种字符；答案可能拆成多个run。
- 对可显示的非w:t载体（如DrawingML文字、文本框、符号、VML、图片等）不能因为提取为空而视为安全。现有范围未支持的对象明确UNSUPPORTED，支持对象需具名审计。
- 隐藏字、修订、批注、未知嵌入对象、外部关系和活动字段沿用原拒绝边界；样式继承导致的隐藏状态也不能作为安全内容忽略。
- source中存在但输出未引用的part必须确实不打包；输出中仍可达的part都应有审计记录。

### B. 精确的允许规则

- 标题：与当前可信标题或已确认后缀做完整匹配，不能用`token in title`子串判断放行任意内容。
- 页码：识别明确页码结构，如“第〈PAGE〉页 共〈NUMPAGES〉页”；若支持英文，显式定义`Page … of …`，不能放行任意“字母+数字”。
- 静态页码数字仅能出现在已验证的页码框架位置，不能将整段`1.A 2.B`当作数字缓存。
- 单独允许tab/空白/换行及受约束分隔符，但删除这些字符后仍有未知文字必须阻断；不能通过“去掉非汉字”来匹配。
- 现有双栏逻辑页使用嵌套PAGE/NUMPAGES算式，应支持其已验证的有限表达式结构。只解析允许的字段与运算，不eval任意字符串，不开放任意Word字段。
- 域指令和域缓存结果都要检查。缓存可能是用户打开Word时先看到的文字，不能因指令为PAGE就允许缓存包含答案；无法验证时阻断或由受信程序重建安全缓存。
- 公式/域的缓存数字可能是旧页数，应与“待WPS更新”的状态区分；但缓存内未知文字不能按待核对放行。

### C. 输出复验与失败状态

- 编译计划记录每个保留part、段落/字段分类、源指纹及允许变更；行为变化升级策略renderer/审计版本，不能复用旧审计结果。
- `page_fields.py`更新字段、`package.py`打包后，对最终输出再次执行同等审计；只校验修改前原件不够。
- 将输出审计接入`quality.py`及`build_inplace_word`返回前。缺审计、未知对象、非法缓存等须失败，不能仅写warning或返回可下载REVIEW。
- `layout_word_only.run_word_only`保持安全检查成功后才`store.save`；失败无新可下载产物，旧候选不可被当成本次成功结果返回。
- 错误需给出part与段落/字段位置、问题类别；公开错误/日志不要抄出完整旧答案内容。教师本地诊断所需摘录需符合现有私有材料边界。
- 保留正常Word-only的“视觉待核对REVIEW”语义、无模型/PDF路径和既有采用/定稿门禁，不为本补修放宽它们。

## 5. 最小失败复现（必须先转为失败测试）

在仓库根运行：

```bash
ZHIJUAN_SKIP_DOTENV=1 .venv/bin/python - <<'PY'
from io import BytesIO
from zipfile import ZipFile
from docx import Document
from tests.word_inplace_fixtures import source_docx, content, spec
from services.draft_first.word_inplace import build_inplace_word

document = Document(BytesIO(source_docx()))
document.sections[0].footer.paragraphs[0].text = 'Answers: 1.A 2.B 3.C'
buffer = BytesIO()
document.save(buffer)
result = build_inplace_word(buffer.getvalue(), content(), spec())
with ZipFile(BytesIO(result['docx'])) as package:
    leaked = any(b'Answers: 1.A 2.B 3.C' in package.read(name)
                 for name in package.namelist()
                 if name.startswith('word/footer') and name.endswith('.xml'))
print(result['quality']['status'], result['quality']['issues'], leaked)
PY
```

修前实际输出为`REVIEW [] True`。修后此例应明确拒绝导出（推荐）；如采用受信清除策略，必须证明只剔除确定的源私有内容、记录操作并独立验证最终包无残留，不能用全删页脚取巧。

## 6. 回归矩阵

| 用例 | 必须结果 |
| --- | --- |
| footer含`Answers: 1.A 2.B 3.C` | 拒绝导出；不能产生可下载学生文件 |
| header含`1.A 2.B 3.C`，无关键词 | 拒绝；证明不是靠英文关键词封堵 |
| 答案拆多个run、混合中文英文/数字 | 合并结构后识别未知内容，拒绝 |
| 合法页码后追加字母答案 | 拒绝；不能仅前缀匹配页码框架 |
| 首页面/奇偶页header/footer分别含未知内容 | 全覆盖，不只检查默认页脚 |
| 允许的PAGE域但缓存包含答案 | 拒绝或受信重建缓存，最终包不能含答案 |
| 图片/文本框/DrawingML/符号等未支持载体 | 明确UNSUPPORTED，不能因没有w:t而放行 |
| 当前样卷中文标题+双栏嵌套页码域 | 通过；WPS仍显示正确逻辑页码，无“未定义的书签” |
| 合法英文标题、受支持英文页码 | 通过或明确说明尚不支持；不将安全拒绝冒称已兼容 |
| 新题正文合法包含Answers一词 | 不因本次页眉页脚规则被误拒绝 |
| 输出打包后注入未知页脚文字 | 最终输出审计能拒绝，不能只依赖编译检查 |
| Worker遇页眉页脚安全失败 | FAILED，store.saved为空，响应无新下载URL |
| 正常Word生成、署名三分支、局部格式 | 不回归；仍无PDF转换、无隐式模型调用 |

每条用例按明确结果断言，不能写成“成功或失败都算通过”。负例建议复用合成夹具，不需要真实答案材料。

## 7. 验证与交付

- 新建`acceptance-runs/word-header-footer-safety-<日期>/`，保留修前失败与修后证据，不覆盖前两轮报告。
- 复跑定向入口：`unittest tests.test_word_inplace_safety tests.test_word_inplace_format tests.test_word_inplace_author tests.test_word_inplace tests.test_layout_word_only`，以及新页眉页脚/域/Worker负例；前端受影响才扩大对应测试和构建。
- 使用真实网页生成并下载正常Word，确认hash与服务端候选一致；WPS核对页眉页脚、署名和末页。独立报告明确自己实测的范围，旧截图不作为新renderer自动通过证据。
- 若改了可见错误行为，按AGENTS实测教师/只读、桌面/窄屏及刷新后状态。非法夹具只放隔离测试数据或专用验收会话，不覆盖用户原卷。
- 修前检索Bug、记录复现；同根因复发沿原ID追加。写变更影响、独立交接和实际任务记录；更新current需走生成命令。原报告保留，追加说明R1原结论被非中文页脚反例限定。
- Notion总览、任务与Bug明细按稳定编号读后更新、回读登记指纹；连接不可用则待同步。finish与200行门禁按项目要求运行，不把门禁PASS当安全验收。
- 不提交推送、不调用计费模型、不发布、不迁移生产数据库，除非接手会话另有明确授权。保留全部已有未提交修改。

## 可直接给实施 Agent 的任务

请实施本文件。先用第5节脚本复现英文页脚答案泄漏，再补语言无关、结构完整的页眉页脚审计和最终输出复验。不能只加Answers关键词；保留合法标题及双栏PAGE/NUMPAGES域，未知内容必须阻断学生导出，Worker失败不得保存新文件。完成回归与正常样卷网页/WPS验证，按项目要求补Bug/交接/Notion记录。继续只做Word，保留已完成的署名与格式继承；未验证的内容明确列出，不再以笼统REVIEW掩盖安全失败。
