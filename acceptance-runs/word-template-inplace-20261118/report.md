# 原 Word 模板原位预览（2026-11-18）

依据 [交接方案](../../docs/plans/2026-11-18-word-template-inplace-handoff.md) 实施；开发记录关联 DEV-25 与 BUG-20261118-002 的范围。仅覆盖 Word 预览与 Word-only 正式导出路径，PDF、难度复核和命题流程未改。

## 实现

1. **预览遇到模板结构差异不再降级空白重排**
   - `services/draft_first/draft_word_preview.py`：有模板时依次尝试既有原位替换（v1）→ 新增模板保真路径（v2）；两者都失败时返回明确错误，不再用 `student_docx()` 从空白重建整卷。无模板的试卷仍用标准排版。
   - 安全校验不降级：v1 因答案泄露、隐藏文字、页脚文字等安全原因拒绝时，不进入 v2；`services/draft_first/word_inplace/structure_mismatch` 只放行“源卷大题/当前章节数量不一致”这类结构差异。
2. **新增 `word_inplace/preview_v2/`**
   - `markers.py`：按初稿题数依次定位原模板题号；支持题号/大题标题混在答案行内（本模板的“三、交流与表达”与第 24 题横线同段、17/18 题同段），在字符级拆分段落并保留两侧 run 格式。
   - `layout.py`：区分卷头、题区、卷尾作文格；按当前题序映射到原题库位，复用原题库位的段落/选项/作答样式；拆分宏启用文档为普通 DOCX 预览包（不保留 vbaProject）。
   - `render.py`：保留卷头与作文格 XML；更新卷名、年级学科、评分表“作业内容”单元；章节标题沿用原标题字号/对齐并保留“一、二、三”编号；题区按来源库位样式生成当前公开内容；作文格不动。
   - `quality.py`：复用 `assert_word_output`（公开节点书签、内容片段、图片、作答区、纸张分栏几何）并检查卷头更新、作文格表格（c14n）保留。
3. **正式 Word-only 导出同一能力**
   - `services/draft_first/layout_word_only.py`：v1 结构不支持时调用同一 v2 预览能力，`strategy=word_inplace_v2`；安全拒绝仍 FAILED，不生成重建文件。

## 本机实测

环境：仓库 `/Users/fangzengxing/zhijuan_spec_v1_4`，HEAD `5dca92db`，桌面 Chrome for Testing 1440×1000，教师侧会话 `2e357637-4118-5615-88a9-f0777268d4d4`，公开初稿修订 1；模板源文件 64,975 字节，sha256 `c1a003eb…`（只读，未改）。API 重载后 `/readyz` READY。

| 操作 | 结果 |
| --- | --- |
| 页面「编辑 → 打印预览 → Word 预览」 | 真实下载 44,037 字节 DOCX，HTTP 200；页面显示“已发起下载”；无页面异常、无非 GET `/v1` 请求（[browser-result.json](browser-result.json)、[页面截图](word-preview-ui.png)） |
| 文档结构 | 3 章、25 题、2 份共享材料、8 个选项、12 个作答区书签齐全；相邻题号连续；第 25 题落到习作区；卷尾 3 个作文格表格按字节保留 |
| 卷头 | 卷名更新为“小学三年级上册语文第五、六单元测试卷”，年级学科更新为“三年级语文”，评分表“作业内容”更新为“第五单元、第六单元”，班级/学号/姓名栏、合并评分表、标题字号与居中保留 |
| 旧卷残留 | 旧卷名、旧年级、“孙悟空/毛主席/那一刻，我长大了”、旧单元“第一单元、第二单元第8课”均未出现 |
| 版式 | OOXML 页面几何与源模板一致（A4 纵向单栏、页边距相同）；LibreOffice 转 PDF 共 8 页（源模板 6 页，属允许的换行/分页变化，未缩字裁图） |
| WPS 目视 | WPS Office 打开新文件，第 1 页卷头、身份栏、合并评分表、章节标题、题号与选项正常显示；左源模板（Quick Look 渲染）与右新稿（WPS）并排对照见 [source-vs-preview-page1.png](source-vs-preview-page1.png) |
| 原文件 | 源模板 sha256 未变；预览不写业务状态、不新增模型调用、不启动排版任务 |

证据文件：[template-preview.docx](template-preview.docx)、[source-vs-preview-page1.png](source-vs-preview-page1.png)、[wps-preview-page1.png](wps-preview-page1.png)、[browser-result.json](browser-result.json)、[browser_word_preview.py](browser_word_preview.py)。

## 自动化

- `tests/test_word_preview_v2.py` 4 项通过：结构不匹配时保留卷头/评分表/作文格与标题样式、按序生成新题、旧题消失；无题号模板拒绝；卷头夹带无法归属文字拒绝；Word-only 回退产生 `word_inplace_v2`。
- 既有原位套件 `tests.test_word_inplace*` 与 `tests.test_layout_word_only` 共 53 项通过；安全用例仍拒绝，不因回退放行。
- 200 行门禁通过。

## 未测试 / 边界

- WPS 只目视了第 1 页；阅读区、作文末页做了文档结构与 PDF 页数核对，未逐页 WPS 目视，也未做缩放倍率统一的多页截图。
- 只实测了当前这份模板；另一份不同结构模板的增题、删题、改变选项数未实测。当前模板题数与初稿题数相同，额外题/缺题分支只有合成单测覆盖。
- 编辑后再次预览、刷新前后状态、其他角色权限、PDF 与正式定稿审批未在本轮实测。
- 源模板为宏启用文档；预览输出已转为普通 DOCX，不携带宏。正式 Word-only 导出复用同一转换，但正式链路未做端到端排版任务实测。
- 旧 BUG-20261118-002 的“模板不匹配时用标准初稿”降级行为已按 2026-11-18 新规则撤回；该 Bug 的其他历史验收范围不变。
- Notion 明细/总览未在本轮连接更新，待同步。
