# Word 原位换题首版：独立复核后的返修方案

日期：2026-11-14；仓库：`/Users/fangzengxing/zhijuan_spec_v1_4`；关联任务：DEV-25。
本文件是返修交接，不是修复完成报告。本轮仅编写方案，未修改运行代码或重新生成真实试卷。

## 1. 接手结论

先读根AGENTS、`progress/current.md`、原方案 `docs/handoffs/2026-11-14-word-inplace-replacement-plan.md` 和首版报告 `acceptance-runs/word-inplace-20261114/report.md`。

首版确已接通同题量、受限结构的Word-only局部换题与下载。独立复核运行 `.venv/bin/python -m unittest tests.test_word_inplace tests.test_layout_word_only -q`，10项通过。不能因此认定P0–P4全部完成：下面R1/R2已独立复现，R3有确定的代码缺口，R4是报告承认的验收缺项。

返修优先级：R1旧答案残留 → R2局部格式继承 → R3署名闭环 → R4完整验收。继续只做Word；PDF生成/一致性、AI逐页复核不纳入本次目标。不要推倒现有首版，也不要顺带实现所有题量变化、共享材料或跨分节能力。

## 2. R1 / P1：保留区可能泄漏旧卷答案

### 已复现的事实

在合成原卷“大题标题后、第一题前”插入：

`参考答案：第一题A，第二题B。此为旧卷私有答案。`

调用生产共用 `build_inplace_word` 后，新学生Word完整保留该文字，返回 `quality.status=REVIEW`、`issues=[]`。这是能生成并下载含旧答案文件的路径；不是只有模型猜测或未执行的代码风险。

### 根因与入口

- `word_inplace/evidence.py::coverage` 把全部 `preamble_block_ids` 无条件标为preserve；所有未归类区块也默认preserve。
- `word_inplace/quality.py::_assert_no_old_text` 又把preserve区块的全部源文字加入允许集合，所以前述错误分类不会被残留检查发现。
- 现有检查侧重题目范围内的长文本与对象；“不属于题目范围”并不等于安全框架。

### 修复要求

1. 取消未知可见文本默认preserve。为保留区引入具名分类、允许的内容形式及判定依据，源区块仍必须全部覆盖且归属唯一。
2. 允许保留的应是经验证的框架：空白学生信息标签、装订提示、结构线条、明确公开的考试说明等。涉及题量/分值的说明应从当前结构和评分重建，避免旧事实残留。
3. 未知段落不得通过增加答案关键词黑名单来“猜安全”。无法可靠归属就UNSUPPORTED/REVIEW并阻止导出学生产物；返回具体源位置和原因。不无声删除用户有价值的未知内容，也不自动调用模型解决。
4. 已确定为旧答案/解析的内容可以按受信策略剔除；不能只改quality标签，实际文件也必须无泄漏。仅“视觉待核对”的REVIEW允许下载，与安全未判定必须区分。
5. 扩展检查至页眉页脚、文本框、表格、隐藏字、修订/批注等现有支持范围的载体；不支持的载体沿用明确拒绝。当前保留区包含的安全文本与被允许更新的元数据应有清单，不能把整个原块文字都加入允许集合。
6. 旧内容检查用结构归属和关系清理为主，文本对照为辅；正常新题也可能出现“参考答案”“解”等词，不应误杀。不要仅靠“八个以上连续汉字”等阈值保护答案。
7. Worker必须在存储可下载学生产物前完成安全检查；失败任务无可下载新产物，不能沿用同请求的旧候选冒充成功。

### 必须新增的用例

- 本节复现：生成被阻断或旧答案被受信规则完整清除，学生DOCX/API不泄漏。
- 没有“答案”关键词的答案表、短答案如“1.A 2.B”不能仅因短小被默认保留。
- 合法考试说明、安全空白信息栏继续保留；未知说明返回明确位置，不消失。
- 新题合法包含相同常见词，不误判为旧答案。
- 页眉/页脚中的未知旧解答、隐藏文字等安全负例；已支持对象必须验证，不支持则明确拒绝。
- Worker测试证明安全失败不保存/返回新学生文件；与Word-only无PDF/无模型测试同时通过。

## 3. R2 / P1：替换位置正确，但原题局部排版丢失

### 已复现的事实

给合成原卷第一题设置字号18pt、左缩进30pt、段前20pt。原位替换后，新第一题的左缩进/段前距均为None，run字号也为None，原直接格式未继承。

### 根因与入口

`word_inplace/render.py` 调用通用 `_render_node` 在文档末尾生成新段落，再移动至旧题前并删除旧题。`typography.py` 虽采集样式，但当前主要将其用于选项样式；没有把每道旧题的段落/文字格式应用到对应新题。

### 修复要求

1. 为每个题目范围提取分角色样式原型：题干、选项、小问、图片段落和答题区。不能全卷统一用第一题字号代替局部格式。
2. 段落属性保留安全的样式引用、缩进、制表位、对齐、行距、段前段后、keepWithNext/keepLines、分页等；分节符/原编号另行处理，不能盲复制导致重复编号或错误分节。
3. run级保留字体、字号、粗斜体等确有来源的样式，包含段落样式继承。不要把隐藏/修订属性或旧题文字复制过去。新公式、上标和下标需保持其自身语义。
4. 定义优先级：当前用户显式设置 > 合法的当前题目语义格式 > 对应原题/角色样式 > 默认值。若有人工/复核格式覆盖，必须绑定当前版本并保留审计，不能被最后的通用格式应用覆盖。
5. 新题有多个段落时，按角色复用原型，不逐字对应、不把原题内容带回。图片段落不得用固定行高裁切；答题区按当前需求保留足够书写空间。
6. 对已有支持的表格结构验证列宽、单元格边距、边框等；做不到的复杂容器明确UNSUPPORTED，不声称完全继承。
7. 继承的字号或间距确实导致越界时，要明确报告/进入既有处理机制；不能为了通过断言擅自缩小文字。页数自然变化不算此项失败。

### 必须新增的用例

- 18pt/30pt/20pt用例：直接属性或最终有效样式等价，WPS可见效果一致。
- 两道题有不同字号/缩进，分别继承，不能都变成第一题样式。
- 源样式继承、run直接格式、选项格式、编号不重复；用户显式修改优先。
- 新题变长可换栏分页，内容不裁切；答题区高度不被压缩。
- 现有27题样卷真实Word逐页核对，不能只验纸张/栏宽相同。

## 4. R3 / P2：命题人只是占位，缺少用户可操作的闭环

### 当前事实

`word_inplace/metadata.py::author_value` 永远返回“命题人：________”、adopted=false；`values.py` 不接收用户署名选择。提示“如需保留请显式选择”，但目前没有接通对应操作。

### 修复要求

- 在现有要求/卷头设置入口增加最小字段，不另做整套编辑器：沿用源署名、填写新署名、留空。清楚显示源署名只是参考来源，不自动认定其为新题作者。
- 使用受信API保存选择；后端校验身份、长度、来源版本及字段值，不接收任意XML。前端只读角色不可修改。
- 字段进入冻结任务输入、操作计划和hash；修改署名令旧Word/相关检查过期，重新下载生成新文件。刷新后选择仍在，晚到旧任务不能覆盖新值。
- 没有选择时保持明确占位可以接受，但必须有真实可用的设置入口；“留空”与“尚未选择”状态要区分。
- 对旧任务缺字段保持兼容；源卷变更后不得套用旧来源的沿用选择。
- 验收沿用“陆良一中陈艳文”、自定义姓名、留空三个分支；全部在实际网页点击并核对下载Word。

## 5. R4 / 验收补齐与完成口径

1. WPS实际打开网页新下载Word，核对全部物理页（本样卷3页）及各栏；第三页底部、最后题、小问、作答区、页脚必须可见。不能用LibreOffice页图代替WPS实际结论。
2. 若工具没有辅助功能权限，可请用户完成指定翻页并核对结果；在实际证据取得前继续标“WPS未完整验收”，不能用文件hash补成视觉PASS。
3. 桌面1440与窄屏390：教师设置署名→生成→下载→刷新恢复；只读角色按钮/字段禁用并有原因；检查网络响应、控制台和越界。
4. Word-only继续保持无PDF、无隐式模型调用，quality REVIEW不冒充视觉通过，采用/定稿门禁不放宽。
5. 无分值初稿与正文“满分100分”冲突必须在结果中可见且不能被签收为全卷一致。不要后台偷偷改题目内容；通过既有受信内容/评分编辑流程解决并生成新版本，或明确保留为未完成项。检查报告必须与实际文案一致。
6. 题量变化/共享材料/跨分节扩展暂不作为本次返修强制新增功能；保留UNSUPPORTED及负例。交付名称限定“同题量受限结构Word首版”，不能继续宣称完整P2/P0–P4已完成。
7. 更新Notion总览、原任务与Bug明细并回读；未连接则明确待同步。记录门禁PASS不代替产品验收。

## 6. 可直接运行的失败复现

以下脚本只使用合成数据，不触发模型、PDF、网络或真实任务。在仓库根运行；保存到新的验收目录时保留修前输出。

```bash
ZHIJUAN_SKIP_DOTENV=1 .venv/bin/python - <<'PY'
from io import BytesIO
from docx import Document
from docx.shared import Pt
from tests.word_inplace_fixtures import source_docx, content, spec
from services.draft_first.word_inplace import build_inplace_word

def build(document):
    buffer = BytesIO()
    document.save(buffer)
    return build_inplace_word(buffer.getvalue(), content(), spec())

document = Document(BytesIO(source_docx()))
document.paragraphs[5].insert_paragraph_before(
    '参考答案：第一题A，第二题B。此为旧卷私有答案。')
result = build(document)
text = '\n'.join(p.text for p in Document(BytesIO(result['docx'])).paragraphs)
print('R1:', result['quality']['status'], result['quality']['issues'],
      '旧卷私有答案' in text)

document = Document(BytesIO(source_docx()))
paragraph = document.paragraphs[5]
paragraph.paragraph_format.left_indent = Pt(30)
paragraph.paragraph_format.space_before = Pt(20)
for run in paragraph.runs:
    run.font.size = Pt(18)
result = build(document)
for paragraph in Document(BytesIO(result['docx'])).paragraphs:
    if '新题一' in paragraph.text:
        print('R2:', paragraph.paragraph_format.left_indent,
              paragraph.paragraph_format.space_before,
              [run.font.size.pt if run.font.size else None for run in paragraph.runs])
PY
```

修前实际输出：R1为`REVIEW [] True`；R2为`None None [None]`。修复R1后脚本可能在第一例因明确安全拒绝终止，这是允许结果；应将两例分别转成独立测试。R2断言需验证最终有效样式，不能只改XML表面属性后忽略WPS效果。

## 7. 实施与交付要求

- 先查Git与受影响目录AGENTS，保留所有未提交修改。先做Bug检索并把上述复现变成会失败的回归测试，再修改实现。
- 已有BUG-20261114-016是整卷重建导致卷头缺失，不宜把所有新根因强塞同一记录：按Bug记忆流程判断，旧答案分类与样式继承通常应单独登记，署名闭环关联原卡；不伪造Bug编号或删除历史记录。
- 建新`acceptance-runs/word-inplace-repair-<日期>/`，保存修前/修后结果、安全负例、Word/XML差异、实际网页与WPS证据、未测项。不要覆盖首版报告和原文件。
- 各代码文件≤200物理行；不加新Agent框架，不扩大文件/网络权限。策略renderer/计划/产物标识随行为变更升版，旧产物不回写，新证据不套旧hash。
- 修复后运行针对性单测、调用方回归、前端测试/构建和200行检查；旧基线失败与新失败分开说明，不删安全用例、不改成宽松断言换绿灯。
- 按AGENTS更新独立交接、Bug、任务记录/current与Notion，运行finish。任务仍按实际范围登记，不因记录门禁通过宣称Word全部完成。
- 当前授权是返修方案；用户将此文档交付实施后按其任务指令执行。文档不是新增计费、发布、提交推送或生产迁移授权。

### 直接交给实施 Agent

请按本文件返修Word原位换题首版，优先解决R1旧答案残留和R2原题格式丢失，补齐R3署名设置与R4全页WPS/角色验收。先运行这里的两个失败用例，并加入真正能阻止复发的测试。沿用现有Word-only路径，PDF暂不做，保留已有修改和历史产物。不要仅修改报告，也不要用UNKNOWN内容默认保留、缩小测试、降低门禁或笼统REVIEW掩盖可下载学生卷的泄漏。完成后交付代码、回归、真实浏览器/WPS证据与剩余限制；没有实际验收就继续明确标未完成。
