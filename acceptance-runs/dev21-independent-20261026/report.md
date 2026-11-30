# DEV-21 六组原版式出卷独立验收

验收日期：2026-10-26（Asia/Shanghai）。结论：**FAIL，六组均未达到原版式学生卷交付标准。**
这是对当前产品的验收结论，不是六组修复完成声明。没有模型调用，没有重跑整单，没有修改数据库、题目、蓝图、UNKNOWN 运行或费用，没有提交、推送或清理 Git。

## 实时阶段矩阵

PASS（技术）只表示该阶段数据已保存或操作成功，不代表教学质量通过。未测表示没有该阶段可验收产物。

|组|结构解析|蓝图|题目生成|文件生成|页面/逐页验收|整卷|
|---|---|---|---|---|---|---|
|地理|PASS，v2|PASS，COMPLETED|PASS（技术），16/16组、60问|PASS（技术），Word/PDF各1份，机械检查PASS；总体REVIEW|网页预览下载成功；逐页FAIL，见G01—G05|FAIL|
|九年级数学|PASS，v2|PASS，COMPLETED|PASS（技术），27/27组|FAIL，独立本地复现NATIVE_LINEBOX_PROBE_TEXT_CHANGED|网页确认没有学生产物；学生卷视觉未测|FAIL|
|一年级语文|PASS，v1|未测，无plan_id|未测|未测，无学生产物|绑定FAIL：HERMES_NATIVE_BINDING_REJECTED / NATIVE_INLINE_BINDING_REQUIRED|FAIL|
|八年级数学|当前会话FAIL；旧source_session有同SHA成功结构|当前会话未测|未测|未测，无学生产物|网页显示解析失败；学生卷视觉未测|FAIL|
|云南扫描PDF|PASS，v2|PASS，COMPLETED|未测|未测，无学生产物|LAYOUT_NOT_LOCKED，版式REVIEW_REQUIRED；学生卷视觉未测|FAIL|
|道法PDF＋2图|PASS，v2|PASS，COMPLETED|未测|未测，无学生产物|LAYOUT_NOT_LOCKED，0个question_bindings；学生卷视觉未测|FAIL|

数据库证据：live-state.json、stages.json、layout-plan-evidence.json。会话ID沿用冻结 scoped-matrix.json。
全部8个原件（含道法2张补充图）与冻结SHA一致；八数旧source_session原件也一致，见 source-identities.json。没有通过复制快照覆盖当前会话。
云南当前为 reference-layout-ocr-v3，8页已有340个OCR候选；旧“0元素”结论已过期。OCR候选不等于可信可编辑题区或锁版。

## 地理实际学生卷逐页验收

检查对象：用户指定PDF及DOCX；浏览器实际下载的两份文件与指定文件一致。下载文件另存 browser-student.pdf/docx，身份记录见 download-verification.json。
PDF八页和下载Word重新渲染八页均已逐页查看。原件也重新转换并查看八页：source-font-correct.pdf、source-render/correct-1.png 至 correct-8.png。
初次通用render_docx.py运行未加载中文字体，所得 source-render/page-*.png 和其中六页PDF是**失败的验收工具输出，禁止作为原件页数或缺字证据**。随后使用项目字体配置及同一 bundled LibreOffice 隔离转换得到正确八页。

|页|原件对照及发现|结论|证据|
|---|---|---|---|
|1|G01：原卷标题下“共36个小题；满分100分；75分钟”位置被替换为“阅读材料，完成第1—3题”，考试元数据丢失、材料提示串入卷首。G02：选择题说明的30小题、每题2分和单选规则丢失，仅剩“一、选择题”。第5题跨页在原件已存在，不归为新增缺陷。|FAIL|geo-pages/page-1.png、word-1.png；source-render/correct-1.png|
|2|第5题选项延续；第6—10题、材料图可见，无明显方框缺字和重叠。新图右侧标“地势分层图”却仅呈现等高线，需教学复核命名及表达。第6题段落空白较原件明显缩减；不能仅以页数一致证明原版式等价。|FAIL（间距差异），题图待复核|geo-pages/page-2.png、word-2.png；source-render/correct-2.png|
|3|第11—16题可见。材料“甲30°N120°E；午高春秋60°夏83°冬37°”为压缩表达，学生可理解性需复核。第16题题干/选项跨页在原件已存在。|局部视觉未见截断；教学待复核|geo-pages/page-3.png、word-3.png；source-render/correct-3.png|
|4|第16—23题可见。第22题材料称“读社区疏散图”，实际以文字提供条件而无对应疏散图，题图引用需要修订或补图；不可将其他题组图片当作该题图。第23题选项跨页沿用原件。|FAIL（材料引用）|geo-pages/page-4.png、word-4.png；source-render/correct-4.png|
|5|第24—28题可见。第28题材料称“读景区两图”，实际没有对应两图，仅文字描述；同属材料引用缺口。地球运动示意图已显示，未把原题图直接当新图。|FAIL（材料引用）|geo-pages/page-5.png、word-5.png；source-render/correct-5.png|
|6|G03：第31、32题原有7分及逐小题分值全部消失；综合题“每空1分”说明消失。G04：32(1)文字实际结束于“该图属____比”，Word XML也如此，属于保存内容不完整，并非PDF阅读器裁切。|FAIL|geo-pages/page-6.png、word-6.png；source-render/correct-6.png|
|7|第33、34题及35题引导可见，分值继续缺失。原件33(1)两个空变一个空；34(2)原件三个空变一个空，答题容量及评分对应需重新核对。初看河流/等高线图的疑点未足以证明错误，**不列为已确认图形错误**。|FAIL（分值和答题字段）|geo-pages/page-7.png、word-7.png；source-render/correct-7.png|
|8|第35、36题可见；G05：原卷6分及逐小题1/2分标记丢失。36(5)仍为说明理由题，保留页底作答空白。未见重叠、明显字体缺字。|FAIL（分值）|geo-pages/page-8.png、word-8.png；source-render/correct-8.png|

整体观察：题号1—36及复合题子题序号保留，数据库60问与36个印刷主题不能混算。八页、图框位置及多处分页保留，但卷首、计分信息、部分间距及答题字段不满足完整复刻。所有页脚换成“第n页 共8页”，原卷带试卷名称的页脚未保留。
**技术检查PASS；逐页视觉FAIL；题目质量未通过完整复核。**答案与盲解均NOT_RUN，60问仍需教师复核。不能用技术检查或本次目视阅读签署教学PASS。

## 九数失败精确位置

使用当前数据库冻结job和已保存results，仅在本地调用现有渲染函数，无模型请求、无生成产物登记、无会话状态修改。
调用链：generated_paper._student_docx → native_generated.render_native_generated → native_lineboxes.preserve_source_lineboxes → native_source_flow.preserve_question_flow → measure(source) → native_linebox_pdf.unchanged_probe。
报错：**NATIVE_LINEBOX_PROBE_TEXT_CHANGED**，native_linebox_pdf.py:22。完整堆栈见 math9-render-trace.txt。
这证明源文件探针转换前后提取文本不一致；本次未进一步认定具体字符/转换器根因。不得删除检查绕过。
网页同时出现“部分题目未完成”和“题目任务已结束，本地文件生成失败”，与27/27组结果不一致；数据库task仍RUNNING/rendering，workflow却failed。属于状态呈现缺陷。证据 math9-desktop.txt/png。

## 实际浏览器验收

环境：本机API8000、Web3002，IAB实际教师视图。六组均打开了对应session并保存桌面及窄屏截图/AX文本，没有冒用原卷预览。
地理：点击学生PDF“预览”，PDF.js显示当前8页及“回归测试 七年级地理学生卷”；点击下载PDF、下载Word成功；刷新会话后再次预览成功；Word预览展示配套PDF。下载版本与数据库登记job/file ID、已有产物核对一致。
证据：geo-desktop-preview.png、geo-narrow-preview.png、download-verification.json、browser-network.json、browser-network-followup.json。实际PDF文件请求HTTP200；捕获范围无HTTP4xx/5xx，存在导航/刷新时ERR_ABORTED，不能记为全链路零网络错误。browser-console.json未捕获warn/error。
其余五组无学生卷，故没有可以执行的学生卷预览下载，明确记未测；仅参考卷入口不算成卷验收。
窄屏说明：viewport请求390×844时，IAB最初实际CSS测得582×1259（narrow-metrics.json），这些 *-narrow.png只证明该实际宽度。随后道法以CDP核实390×844，见viewport-390.json、civics-390.png；截图显示缩小内容/大片空白，未给390像素全组适配PASS。严格390宽度全组验收仍未完成，不能宣称APP-E2E通过。
所有临时viewport/emulation设置已恢复。

## 修复记录和Notion审计

record-audit.json：BUG-20261024-006证据路径含绝对/tmp及说明文字，导致“Path must remain inside the project”；007、008状态FIXED但verified_at为空，校验失败。009有本地事件与旧局部单测证据，但不是当前成卷验收。
006—009在 notion-sync.json 均无登记。通过Notion MCP读取005，仍是最初“地理缺题区、九数选择图无法绑定、云南0元素”内容，未包含本轮最新进展；精确搜索009未返回同ID页面。这里只证明同步闭环缺失，不猜测所有远端页面是否存在。
本次执行 bug_memory.py search --task DEV-21 失败，保留命令失败事实；未伪造搜索成功。finish --task DEV-21 **FAIL**，详见finish.log：旧交接文件快照过期，Bug记录核对失败。没有复用历史finish PASS。

## 剩余工作与签收条件

1. 地理修复卷首/分值绑定、32(1)残句和图文引用；保留已有题目，只改明确失效字段，重新校验版本并从现有内容本地成卷。按八页重新比对，完成教学复核。
2. 九数诊断探针文本差异并修复来源转换，保持负例和防篡改检查；仅重建文件，核对27组全部进入学生卷，再逐页验收。
3. 一语只修当前内联绑定，保留结构v1；有效绑定后完成蓝图和题目/文件阶段。
4. 八数复用已核验同SHA旧结构，经正式流程建立当前绑定及蓝图，保留失败作业审计；不整单重解析。
5. 云南审阅340个OCR候选、建立可信题区/图片绑定；道法分类4页元素、绑定题区和补充图；均需锁定后再生成学生文件。
6. 修正状态呈现和Bug记录，更新Notion并回读登记；完整执行六组桌面及390窄屏验收、记录门禁。

本次0/6达到完整交付标准、1/6已有文件、2/6题目任务完成。这是当前六个指定样本的状态计数，不是首轮成功率，更不能推导任意试卷95%成功率。
