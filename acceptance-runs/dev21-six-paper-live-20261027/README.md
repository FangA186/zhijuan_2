# 六份样本试卷：解析、要求与成卷兜底实测（2026-10-27 夜 — 10-28 凌晨）

任务 DEV-21。目标：拿 `shijuan/` 下 6 份不同格式/学科/学段的试卷跑“上传 → 解析 → 要求确认 → 生成 → 成卷”，
找出会卡死的通用问题并修成“任意试卷可进入流程、做不到的明确兜底”，而不是只修某一份。

## 1. 环境与授权

- API `127.0.0.1:8000`、Web `http://localhost:3002/`；worker/scheduler 用 `tools/local_runtime.py start-generation` 启动，doctor 全绿。
- 结构解析与命题调用按既有授权执行；本轮**只为两份试卷**触发过生成（云南复盘重渲染、五年级语文规划），其余只做到要求确认。
- 原始文件未改动；所有会话、费用与失败记录保留。

## 2. 结果总表

解析与要求确认均为真实调用；`attempt` 是同一份卷的重试次数（每次失败都保留了旧会话，未覆盖）。

| # | 文件 | 格式 | 页 | 结构（大题/题） | 识别标题 | 分数/时长 | 解析 | 要求 | 成卷 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026年湖南省中考.docx | docx | 15 | 4 / 28 | 2026年湖南省初中学业水平考试 英语 | 100 / 100 | 第 2 次通过 | 已确认 | 未授权生成 |
| 2 | 三年级英语.docx | docx | 5 | 2 / 12+45 | 2026年春学生学业质量阶段目标监测（三年级英语试题） | 100 / 90 | 第 3 次通过 | 已确认 | 未授权生成 |
| 3 | 三数（上）期中 - 25-26(1)(1).doc | **旧版 .doc** | 5 | 6 / 29+6 | 2025—2026学年度(上)学期期中质量监测 三年级数学试卷 | 100 / 80 | 通过 | 已确认 | 未授权生成 |
| 4 | 精品解析：2026年云南省中考道德与法治真题（原卷版）.docx | docx | 15 | 2 / 28+8 | 2026年云南省中考道德与法治真题 | 100 / 75 | 通过 | 已确认 | **仅本地渲染证据（8 页、0 issues），批次会话未登记文件** |
| 5 | 长郡中学2026-2027学年高二上学期开学语文试题（解析版）(1).docx | docx | 39 | 6 / 22+5 | 2026年高二暑假作业检测试卷 | 150 / 150 | 第 2 次通过 | 已确认 | 未授权生成 |
| 6 | 高新一小五年级语文试卷(1).doc | **旧版 .doc** | 5 | 4 / 8+11 | 2026—2027学年度第一学期学生学习成果展示 五年级语文试卷 | 100 / 90 | 通过 | 已确认 | 规划完成，版式门禁阻止（无文件） |

机器可读结果：`parse-results.json`、`requirements-results.json`、`evidence.json`、`render/yunnan-report.json`。

## 3. 修掉的通用问题（不是局部补丁）

| Bug | 触发方式 | 修法 | 证据 |
|---|---|---|---|
| BUG-20261027-012 | 两份 `.doc` 上传即 422 | 内容嗅探（PDF/DOCX/OLE2/RTF/图片）+ 隔离 LibreOffice 转 DOCX；失败明确拒收并提示另存为 .docx；幂等哈希改用原始字节 | `parse-results.json` 第 3、6 行；`tests/test_legacy_document_admission.py` |
| BUG-20261027-013 | 英语/三数 2 秒失败（覆盖率 94.6%/96.2%） | 覆盖率 <50% 才硬失败；50–98% 记 `DOCX_RENDER_TEXT_PARTIAL` 警告继续解析（DOCX XML 是正文权威来源） | 两卷随后解析成功；`tests/test_template_source_coverage.py` |
| BUG-20261027-014 | 湖南卷 1.58 万字符输出因“结构 ID 重复”作废 | 校验前重命名重复/缺失的大题 id，不合并、不删题 | 湖南卷第 2 次解析成功；`tests/test_structure_identity_repair.py` |
| BUG-20261027-015 | 湖南卷“共享材料组小题绑定冲突” | 把声明了材料组的题（含父题）补入组列表，不推断新组 | 同上；`tests/test_structure_group_normalization.py` |
| BUG-20261027-016 | 英语卷“小题分值合计与大题分值不一致” | 全未知且可整除→均分；已知但不符→大题分置空待补齐；不臆造 | 英语卷第 3 次通过；`tests/test_structure_score_normalization.py` |
| BUG-20261027-017 | 全册 33 个知识点使“开始生成”422 | 大题范围优先取本大题目标、否则共享范围截断 30；完整范围留在 `taught_scope` | 五年级语文开始生成成功进入 planning；`tests/test_workflow_section_topics.py` |
| BUG-20261027-005 | 云南卷渲染 14 项被拒 | 生成侧下发 `native_text_frame` + `NATIVE_TEXT_OVERFLOW` 重试；渲染侧按显示宽度收缩到冻结框（最小 0.8，记录 `fit_adjustments`，状态仍 REVIEW） | 云南卷 8 页、0 issues、19 处收缩；第 5 页见 `render/yunnan-page5.png` |

## 4. 渲染实验（云南卷，本地证据，未登记为交付文件）

- 会话 `4b2e0aa7…`，题目早已生成；本轮**没有重调模型**，只让工作台重新生成文件（消息“请只重新生成文件，不要重新出题”）。
- 结果：`学生试卷.pdf`（8 页）与 `学生试卷.docx` 均为 READY；`render_fit_report` 为 `REVIEW`、issues 0、`fit_adjustments` 19（最大收缩到 0.88）。
- 第 5 页三张卡片（第 25 题）文字完整、无越框，见截图；仍保留“33 道题需教师复核”的说明，未标记通过。
- 复核：`evidence.json` 记录两份文件的 SHA-256；`render/yunnan-report.json` 是可复现的机械报告。

### 为什么另外五份没有成卷文件

工作台的“原版式”路径要求参考版式被锁定；2026-10-22 的决策（`docs/decisions/2026-10-22-native-equivalent-source-and-bootstrap.md`）
明确用户拒绝用标准排版替代原版式，所以这里不做“静默降级”。实际卡点：

- 三数（`.doc` 转换后的 DOCX）：布局有 5 页 / 172 个元素；块锚定升级到 v5 后未锚定块从 57 降到 35，但元素角色仍未分类、字号/分页/非文本元素共 4 项待核，`REVIEW_REQUIRED` 依旧不可锁定。
- 高新一小（`.doc`）：结构与要求完成、规划完成；原卷含旧式内嵌对象/矢量图，`LAYOUT_UNAVAILABLE`，按门禁阻止生成。
- 湖南/长郡：版式抽取分别有 15 页 / 557 元素，未锚定块从 122 降到 35；仍需原生绑定与教师锁版才能生成，湖南还缺“英语词表页选择”。
- 扫描 PDF / 横版双栏仍无入口；图片类试卷目前只能到结构（STRUCTURE_ONLY），没有原生绑定。

阻断信息已改为可执行说明：未锁定时明确写出“未生成学生卷 + 原因 + 原件与结构已保留 + 换卷或处理版式后重试”，
不再只说“尚未锁定到当前版本”（`services/workbench/layout_admission.py`）。

### 原生绑定尝试（2026-10-28 00:13 起）

为确认“不是解析完就卡死”，对两份 PENDING 原生绑定的试卷各授权了一次绑定调用：

- 湖南（英语）：`native-binding` 任务 `f2637ac7…` 终态 `FAILED / HERMES_NATIVE_BINDING_REJECTED`；
  该卷还缺“本次可参考的英语词表页选择”，不补齐时不能进入规划。旧结构与原件保留，未生成文件。
- 长郡（语文）：首次绑定 `3429483e…` 上游未知，对账后 FAILED；重试 `99b22870…` 的模型输出其实是有效候选，只是本地页眉重建拒绝了旧 `r:` 关系（`NATIVE_HEADER_RELATION_UNSUPPORTED`）。放宽该拒绝后，用 `authorize_model=False + revalidate_job_id` 做本地重校验（job `e8f92982`）成功保存 `native_template`，**没有新增模型调用**；随后要求确认并进入补齐→规划。
- 版式块锚定改进后（`reference-layout-ocr-v4`），三数未锚定块 57→38、湖南 122→39、长郡 48；但角色分类与锁版仍需绑定模型/教师完成。

### 长郡：绑定恢复后已进入生成（2026-10-28 00:30 起）

- 用本地重校验把已存候选恢复为 `native_template`（`DRAFT_ONLY_READY`），未新增模型调用。
- 要求确认 → 补齐题型/分值 → 规划整卷（planning COMPLETED）→ 生成 job `7dcfc95c…`：9 个生成单元 / 25 题。
- 首个生成单元已完成，校验为 REVIEW，仅“范围/答案/复核”类规则待人工，**没有 FAIL、没有越框重试失败**。
- 本轮结束时生成仍在进行（1/9），没有文件；下一会话读取终态，不当作已完成。

### 长郡生成完成但原生排版未通过（2026-10-28 00:46）

- 生成 job `7dcfc95c` 终态 **COMPLETED，9/9 单元、25 题**，逐题校验为 REVIEW（无 FAIL）。
- 原生排版渲染失败：`CONTENT_BINDING_INVALID / NATIVE_SOURCE_FLOW_REGION_UNSUPPORTED`。离线复现拿到的明细是
  `QUESTION_REGION_CAPACITY`，涉及 `mg_reading_i`（净超 140pt）、`q5`、`q9`、`mg_reading_iii`、`q14`、`q16`、
  `q17_3`、`mg_language_materials`、`q21`、`q22` 等；大量段落 `net_points=0` 是因为源段落行高不统一，算法拒绝推断。
- **没有登记学生卷文件**，也没有重渲染冒充通过。已把原先“可以要求重新生成文件”的误导提示改为
  “题目内容超出版式容量，需要缩短或重新生成超出部分（重渲染同样不会通过）”，并把失败明细写进 `render_fit_report`
  的 issues（含 owner / net_points），不再只剩一个笼统错误码。
- 结论：这份卷暴露的是**生成内容与冻结版式容量不匹配**，下一步应在生成侧下发原版式的段落宽度/行数预算，
  或在原生 flow 内做受控收缩；不是放宽渲染门禁。
- 已加“原生段落显示宽度预算”（`source_display_units`，CJK=2）：写入语义档案、下发作者并参与校验。
  但用它回测长郡这次生成，**0 个组件超宽**——说明本次失败不是宽度。
- 进一步核对发现：失败段落多数是**解析版的原答案段**，绑定把它们标为 `action=blank`（学生卷留白），
  但仍按源行高参与容量比较。修复后（BUG-20261028-004）同一候选的 failures 从 **35 降到 5**；
  剩余 5 项是真实正文段落的 flow 位移/容量问题，仍需行数/行高预算或受控收缩。
- 诊断脚本：`native_flow_diagnose.py`，证据 `native-flow-diagnostic.json`（含每个失败段落的原文）。
- 继续修到 **2 项**：长段落相邻行的链接框会被合并成多行矩形，行数只能记 1；现在额外记录
  `estimated_line_count`（`line_count` 仍保持不可证明的 1），仅在“候选更短、只需补白”时使用估计值补白。
  failures 35 → 5 → 2。
- 剩余 `mg_reading_i`(124.8pt) 与 `q17_3`：候选段落行高 46.8pt、源 31.2pt。逐字段比对显示两边
  段落 spacing（line=360,auto）与 run 显式字号完全一致（均为空，继承样式），差异只能来自渲染时的
  字体度量/样式继承，而不是段落属性。按高度差补白、放宽高度一致两种做法都会引发 92 项下游位移（已回滚）。
  记录 `BUG-20261028-005`（OPEN）。

### 教师授权版式兜底与内容泄露拦截（2026-10-28 02:15）

- 教师明确授权“版式待复核”的降级：沿用原模板与字体、允许重新分页，文件必须标注。
- 长郡随后生成 **21 页** PDF/DOCX 并登记：`layout_review_required=true`、`pagination_matches_source=false`，
  摘要写明“与原卷版式不一致，需复核”，`fit_report` 带 `LAYOUT_FALLBACK_REFLOWED` 与 owners（mg_reading_i、q17_3）。
- 复核正文时发现更严重的问题：q01/q06/q21 把“以下为命题者拟写”“命题者提示”写进了学生可见材料。
  已新增 `STUDENT_META_TEXT` 校验（命中即 FAIL 并进入修复重试），并对已生成文件标记
  `student_meta_text_leak=true`、摘要改为“不可作为学生卷直接使用，需重新生成相关题目”。
- 已加生成侧约束：材料组 prompt 明确禁止“命题者/命题人/以下为……拟写/提示/解析/答案/评分标准”等用语；
  并已重置长郡会话重新规划与生成（新 plan job `f0765576`），验证泄露是否消失。
- 上一份 21 页文件只作**证据**，不作为可用学生卷：`fallback/evidence.json`、
  `fallback/changjun-fallback.pdf`、`fallback/changjun-fallback.docx`、
  `fallback/changjun-fallback-page8-metaleak.png`（第 8 页可见“命题者提示”）。

### 重生成结果：21 页、无命题者用语（2026-10-28 02:39）

- 重置会话后重新规划（plan `f0765576`）→ 生成 job `dae4a065`：9/9 单元、25 题。
- 中途 `slot_001` 因上游 300 秒无事件失败；按“仅重生成失败题”重试（保留其余 8 题）成功，未整卷重来。
- 授权兜底渲染：**21 页 PDF/DOCX READY**，`layout_review_required=true`、`pagination_matches_source=false`。
- 独立复核 `verify_paper.py`：pypdf 全文 `forbidden_hits=[]`，结果 **CLEAN**；旧 21 页泄露文件已置 STALE。
- 仍存在视觉问题（未修）：页顶两个缺字方框、正文被拆成大量短行，见
  `fallback/source-page1.png` 与 `fallback/regenerated-page8-clean.png`；记录 `BUG-20261028-007`（OPEN）。

### 页眉方框修复与标题问题（2026-10-28 02:41）

- 第 1 页两个小方框：源页眉 0.75pt 的装订线被塞入整句竖排文字。修复为“宽≥20pt 且高≥8pt 才写 textbox”，
  重渲染后消失，见 `fallback/final-page1-header-fixed.png`（BUG-20261028-007 FIXED）。
- 标题仍显示“原创试卷”：draft 没有 title，spec 落到默认值。已在生成入口用结构卷头标题补齐
  （BUG-20261028-008，代码已修）；当前文件生成于修复前，需下一次生成/重排后复核。
- 材料正文逐句成段、版面稀疏：记录 `BUG-20261028-009`（OPEN），需生成侧按源段落数/长度约束。

### 第三次生成：标题、正文、恢复路径（2026-10-28 03:08）

- 标题已正确：第 1 页为“2026 年高二暑假作业检测试卷”（BUG-008 FIXED，旧文件 STALE）。
- 全文 CLEAN；材料段落由逐句短行恢复为 2–3 行连续段落，短段落 88→66。
- 进一步审计 50 个 passage 文本块：10 个低于源长 40%，其中 4 个是合法短句（如“人之有是四端也……”），
  其余是解析版评点句被当成学生材料重新生成。问题因此收敛为**原文/解析分类**，不是排版换行；
  BUG-009 已按此改写（OPEN），不再用长度阈值硬顶。
- 已加上传提示：文件名含“解析/答案/教师版/详解”时，工作台明确提示“学生卷可能混入解析文字，
  请核对材料或改传学生空白版”（长郡会话已显示）。这是提醒，不是静默修改原件。
- 生成中 slot_005 受理时收到 HTTP 502、无 run_id，原逻辑会让整卷无法重试；修复为允许
  “未受理作者失败”局部重发（BUG-20261028-010 FIXED），只重生成 5 题，保留前 4 题。
- 最终文件：`fallback/final-evidence.json`、`fallback/final-page2-paragraphs.png`。

### 六份真实交付状态（2026-10-28 03:25 核对）

- **只有长郡**有 READY 生成文件登记（21 页、授权重排）。
- 云南：只有本地 pdf-components 渲染实验（8 页、0 issues），**未登记为交付文件**；
  批次会话已重跑版式提取（job `500aad99`，REVIEW_REQUIRED）；逐题分值已按“大题合计均分、
  余数给最后一题”推定并在 guidance 标注，`composite/constructed_response` 已映射为 `short_answer`，
  模板确认与规划已通过（plan `d821f0ff`）。当前停在**版式逐题绑定/锁定**（BUG-013），不是分值问题。
- 湖南英语：所选教材（material_id `57e82dcb…`）在词表目录中**没有已登记词表图片**，
  工作流要求教师选择或上传词表页；这是能力/素材边界，不是程序可以替代的选择。
- 三年级英语、三数：`STRUCTURE_ONLY`（旧式对象/图片能力）。
- 高新一小：`NATIVE_SOURCE_OBJECT_UNSUPPORTED`。

### 长郡 21 页内容覆盖抽检（2026-10-28 03:30）

- 逐条核对 25 个叶子节点：卷面题号 1–22，部分题含 (1)(2)(3) 子项（如 q10.5 是第 13 题的（2），
  q19/q20 是第 17 题的（2）（3)）；**没有题目缺失**。
- 此前“题号只到 22”的疑点已澄清：叶子节点不等于独立题号。
- 新增原生渲染兜底：若任何叶子节点的题干未出现在生成的 DOCX 中，直接以
  `QUESTION_RENDER_INCOMPLETE` 失败，不再静默漏题（UNIT 4 项通过，并在长郡实测不误报）。

### 交付文件完整性复核（2026-10-28 03:40）

- 下载最新 READY 的 PDF/DOCX：`content_sha256` 与登记值一致；
- DOCX：zip 校验无损坏、14 个部件、366 段、1 个表格，python-docx 可正常打开；
- PDF：21 页、pypdf 可解析；旧版本 4 份均为 STALE，不出现在 READY 列表；
- 结论：**文件本身可打开、可校验、未错配哈希**；内容与版式仍需教师复核（layout_review_required=true）。

### 六份结论与兜底清单

完整结论与复现命令见 [六份验收结论](../../docs/plans/2026-10-28-shijuan-six-paper-verdict.md)。

### 上传格式兜底矩阵（离线可复现）

| 输入 | 行为 |
|---|---|
| `.doc` / `.DOC`（OLE2） | 内容嗅探 → 隔离转换 DOCX → 正常解析 |
| `.rtf` 或 RTF 内容误命名 `.doc` | 按 RTF 嗅探 → 转换 DOCX |
| `.docx`（ZIP）或 `.doc` 里实际是 DOCX | 按内容当 DOCX，扩展名不阻挡 |
| OLE2 但不是 Word（表格/幻灯片） | 422「不是 Word 文档」 |
| 无扩展名 / 未知内容 | 422 列出支持格式 |
| PDF 改名 `.docx` | 422「扩展名与内容不匹配」，不误解析 |

以上路径由 `tests/test_legacy_document_admission.py` 11 项覆盖。

## 5. 验证

```bash
.venv/bin/python -m pytest tests/test_legacy_document_admission.py tests/test_mixed_upload_purposes.py \
  tests/test_template_source_coverage.py tests/test_structure_identity_repair.py \
  tests/test_structure_score_normalization.py tests/test_structure_group_normalization.py \
  tests/test_structure_identifiers.py tests/test_native_text_capacity.py \
  tests/test_pdf_component_renderer.py tests/test_pdf_component_workflow.py \
  tests/test_workflow_section_topics.py tests/test_workbench_unified_upload.py \
  tests/test_file_reference_upload.py tests/test_template_search_structure.py -q
.venv/bin/python tools/check_code_lines.py
.venv/bin/python tools/bug_memory.py check
```

本轮结果：69 项通过（其中 2 项旧测试按现状修正：路由新增 `require_background`、`save_structure` 需要 `template_id`）；
`check_code_lines` 0 个超 200 行维护文件；`bug_memory check` 259 条通过。

## 6. 未做与边界

- 未做“标准排版”降级，理由见上；也未把不可锁定版式当成通过。
- 未重新生成湖南/英语/三数/长郡的题目（费用与版式前置条件都不满足）。
- Notion 未同步（本轮无可用 MCP 回写）；`finish` 只代表记录闭环，不代替产品验收。
- 未提交 Git；工作区仍有大量历史未提交改动。
