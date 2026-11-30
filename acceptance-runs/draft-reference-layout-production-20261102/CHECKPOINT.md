# 持续实施检查点 2026-11-02

目标仍是完成原方案F1–F5、L01–L17及真实页面/WPS/六文件验证。当前未完成，不关闭DEV-25或目标。

本轮新增：
- template_inventory.py：Word顶层区块/段落稳定锚点、实际分节、图片、文本框文字清单。
- draft-container-binding-v1契约与container_binding.py：逐源区块分类、固定框架文字字段完整声明、当前章节完整有序映射、同一框架可克隆给多个新章节、源/内容hash冻结；不按旧题号替换。
- render_template.py/template_fields.py/template_fonts.py：原Word框架clone + 当前PaperContent完整递归填入；真实多分节保留；原文字清除，仅受信字段恢复；当前分值/无分值分别输出；公开图片hash验证；最小安全OOXML包与显式字体配置。
- 11项定向测试通过，200行门禁通过。无业务会话写入、无模型调用、无历史修改。

尚未接入生产。总评分表暂明确拒绝，不得绕过；原卷作答框/作文格须进一步支持。字体固定Songti SC/Arial，尚需核对主机字体和WPS。不能将合成样例测试当真实卷验收。

接续动作：
1. 完成scoreboard动态列和独立书写分，补section合计不重复计分。
2. 模型语义分类任务基于source inventory及当前章节生成受限映射，经可信compile后渲染；使用现有Hermes/DSH运行与持久化未知语义，注册专用role/schema/skill，禁止假定旧semantic-rebind输出契约可直接复用。
3. 布局binding已有011表可以保存新mapping；source和profile引用一并冻结，显式采用创建新布局revision，确认和artifact读取effective spec而不改历史spec。接入页面动作、状态、预览和生产worker。
4. 真实DOC→模型映射→Word/PDF视觉比对→逐项页面点击与WPS；再用shijuan另一DOCX和图文样本回归。

新适配选择理由：旧原生public-question renderer强制源atom数量与新题atom双射、叶题正分值，因此无法直接承担题数变化的draft-first。本轮选择原方案允许的抽取公共渲染能力方式，复用安全包、当前内容树及公开资产校验，新增容器级绑定，而不是伪造旧蓝图/分值/审批。该路由仍需生产集成和验收。

## 生产接线与真实页面检查点（续）

已新增layout_worker/repository_layout/layout_state与HTTP layout-jobs/status/preview/adopt路由；实际页面DraftLayoutPanel已可点击。来源冻结、语义候选、preview、显式采用、append-only011绑定、effective spec overlay及artifact worker真实模板路由已接线；未采用过候选，当前内容/评分/spec/确认仍保持历史。

首轮真实页面点击任务b1f5dcd3-be77-47b0-9804-6d8d77b25a22，当前终态FAILED，错误为源模板无Table Grid。已补template_styles，并修复后处理错误不应请求模型重试。基于该候选只在本地重渲染，又发现原页眉对象不支持；新增严格限定直线/矩形/公开标签的template_headers，通过可选header_builder接到原安全包，不放宽旧调用方。原图案填充改无填充，保留线条/框/文本位置，需WPS视觉复核。

本地real-container-unscored.docx/pdf已生成，PDF8页。已看第1/8页：装订线、信息栏、总评分表出现；模型却选择普通任务标题作为章节框，丢失大题评分框。已新增compile阻断：存在score_label框架时每个当前章节必须使用该类框架；模型提示同步加强。另修新字段run继承原主导rPr，避免标题落回Normal。

页面已实测FAILED后loading结束、显示错误、重新准备按钮恢复；browser-first-layout-failure.png。旧六文件仍可见。尚无新正式文件。

17项框架/评分表/页眉/多分节针对测试通过，101+15全draft测试为上述最新页眉和框架守卫前的一次通过；下一检查点需重跑受影响安全回归。构建通过。

重载经过当前数据库RUNNING/QUEUED=0及精确PID归属验证，只重载当前Worker/API；没有停止broker/scheduler/DEV08，没有更改历史RECONCILING。标准stop-generation会因历史UNKNOWN拒绝整个栈收尾，所以未用其取消历史任务。reload-before.json记录原未知ID。

剩余关键点：模型新候选正确选择评分框；作文作答区需原网格/容器支持，长下划线当前会换行导致8页；教师答案安全缓存依赖、伴随答题卡/教师策略明确；编辑/撤销后的新绑定；显式标准选择；完整真实WPS/桌面390/角色/六文件/更多shijuan样本。

## 2026-11-02 再续：真实输出、隔离DB与锁屏

当前 Mac 已锁定，CUA 明确返回不能自动解锁。已向用户异步请求醒来后手动解锁；未绕过锁屏。第二轮之后的页面/WPS点击均未验证，不能标APP-E2E。

第二轮deaf9073已COMPLETED，一次映射；第三轮101b5743-5d94-4ec2-9f21-c3f6edc9fc85已COMPLETED，一次映射且answer_frames将当前q20_as映射到原b84作文网格。第三轮通过业务仓库发起，因锁屏未从页面点击，已明确区分。

真实PDF逐页发现并修复：新题表格按整页宽度越过装订线（现扣除gutter按实际栏宽）；长下划线换行（现按作答行绘制边框）；Word相邻边框合并（新增between）；作文网格空白间隔行因atLeast及文字网格膨胀（仅空白网格恢复原exact高度，不缩减书写行）；总评分表数字换行（单独满分行，清楚显示100及书写2）；第一轮遗漏的大题评分框已由模型重映射且服务端守卫阻止普通标题替代。

本地最新scored-v5.docx/pdf为5页，同字体配置与转换器的source-comparable.pdf也是5页。scored-v5-quality.json：当前文字在Word/PDF均无缺失，0题意图片=0输出图片，纸张/分栏保持，机械PASS；仍注明视觉/WPS_REQUIRED。此前scored-v4的6页已全页查看，发现总评分表数字竖向折行后修到v5；v5目前只查看首页，下一轮需继续逐页。旧8页/7页失败候选仍保留。

生产层继续补充：教师答案依赖指纹排除纯版式/确认生命周期差异，但保留内容/实际分数/题意要求/资产，确保纯布局变化复用已生成答案；伴随答题卡/教师Word为明确A4策略；确认/产物绑定layout版本；修改/恢复后同章节映射自动重新编译并append新binding，改变根章节时保持STALE；标准版式显式选择API/UI；迟到文件不能将STALE重写READY；旧renderer预览需刷新、服务端采用前重编译比对。当前RENDERER_VERSION=draft-containers-20261102.2。已加入无模型rebuild预览入口，尚未在实际页面点击。

模板机械quality已接预览结果及学生artifact门禁，缺内容/图片、几何改变或major分页超限不得成为成功定稿。最新UI还需展示quality失败原因并禁用采用（未完成）；末轮数据库采用fixture现需quality字段。

隔离数据库zhijuan_layout_it_20261102执行003–011建表，不修改日常DB。原draft集成3项通过；新增布局集成5项通过（其中含原3项），证明显式采用/确认/文件冻结/撤销新增绑定/旧确认和文件失效/旧spec不改/绑定不可变/标准显式选择。该DB无连接生产scheduler，未删除。

另一份真实来源shijuan/三年级英语.docx在隔离DB跑模型2b13b4d8-a6ab-43c5-a49b-eb2984e2d538，3次有界候选后COMPLETED；来源116区块、15源图片。使用受控新内容（Reading/Words/Writing、一个公开三角图和表格）生成1页，已视觉检查题图及表格可见，源题内容不沿用。证据cross-sample/，这证明非当前文件名/ID写死及图文通路，不是整份原英语卷业务签收；源/输出页数差异的major门禁还需记录。

后续优先：1. v5全页/负向安全与最新回归；2. 预览quality UI并验证无模型重建；3. 当前真实布局采用与六文件（答案复用），所有旧版本保留；4. 真多分节DOCX与更多负向样本；5. 用户解锁后桌面/390/角色/刷新/下载与WPS对照；6. 新REPORT、BUG/Notion/finish闭环。目标仍active/DEV-25 IN_PROGRESS。

## 末轮进展补充

主样卷最新scored-v5.docx/pdf为5页（与同引擎同字体原件5页一致）；总评分表改为题号/满分/得分三行，书写2与总分100清楚可见；q11/q18小计单独标示不参与重复求和。空白作文网格保留原22.25pt书写行与5.55pt间隔行，24行不减。scored-v5-quality.json已PASS，但最新仅首页已看，余页还要重看，不能把v4视觉结论沿用成v5全页通过。

template_quality已校验DOCX/PDF当前文字、题意图数量、真实分节纸张/分栏与major分页范围；PDF提取只排除受信装订/评分框标签和页码字段，未删除题干数字或正文。跨页长材料最初被页脚插入导致误报，已按精确字段修正。3项质量门禁测试通过（缺文字/缺图/几何变化拒绝），所有视觉/WPS字段保持REQUIRED。

quality失败现在前端显示具体原因并禁用采用；本轮前端源码已修改、构建及状态测试通过，但锁屏后未点击验证。总测试最新全套117+15通过（之后仅质量3项、界面与测试改动）；隔离布局数据库5项通过。另有新117后追加的质量测试和最后排版调整需在下轮再跑适当回归。

跨样本英语图文输出已实际查看一页：公开蓝色三角图、Word表格和作答区都可见，无裁切；已保留该模型三次候选与产物。当前样本为受控三问，不把来源整份试卷所有原题搬进输出，不能据此宣称整份英语业务验收。

## 已完成首套新原版式六文件（HTTP，非GUI点击）

- 生产预览刷新d8f82c60-592a-40f3-960f-81cb0a94029f：无模型重调，5页无分值参考版式，机械PASS。
- 通过HTTP采用布局v1/binding v1，重新确认评分v6；内容仍v6。
- 文件任务18a15e26-1bf8-485d-a284-11801c47dc74 COMPLETED，6/6 READY。学生PDF5页、答题卡7页、教师答案10页；downloads/为实际URL下载，全部sha匹配，3份Word均可被python-docx重新打开。
- download-verification.json证明content、实际评分items、数据库冻结spec、原teacher_source及原7719任务六文件字节均未改；所有新artifact记录layout_revision=1/binding_revision=1。教师答案复用7719ad3f，无新答案调用。
- 已检查学生PDF全部5页，答题卡7页和教师10页联系表；另外放大检查教师作文细则页、答题卡表格页，未见裁切/乱码。WPS仍未验证，已再次检测Mac锁屏。

## 后续收口中发现的问题

- 新增题目后同一提案追加作答区被旧scope守卫拒绝：仅将成功新插入节点加入该提案的内部作用域，已有未选节点仍拒绝。单测5项、隔离布局集成7项通过（包含编辑新增题数、恢复、晚到文件不能复活STALE）。
- 安全包会清除所有书签，新原生路径此前因此丢失公开节点书签。已在清除源书签后，仅依据当前公开节点恢复唯一新书签，覆盖章节/题目/材料/作答区；不保留源书签。保留mc:Ignorable依赖的命名空间，避免Word兼容错误。已升级renderer为draft-containers-20261102.3，旧预览不得直接采用。
- 新上传现在分别保存原始DOC/RTF和转换DOCX的资产/sha，记录转换器；旧上传没保存转换前原件的，不再把转换hash冒充原件hash，保留null并使用已知转换资产。原历史数据不回写。当前layout v1是这一修复前的旧提取元数据，正在用新提取信息刷新到下一版；不将旧来源字段当成可信原始DOC证明。
- 3分节DOCX真实模型d25d4d0e一次完成，保持3→3分节及纸张/栏设置。首次实际渲染发现固定行距裁图，已让图片段落自动撑高、按栏宽/页高约束比例并增加质量拒绝规则；image-fixed.pdf两页已看，蓝色题图恢复。该控制样本只有3道新题，因此5→2页被major分页门禁正确拒绝，不能采用；不算整卷业务通过。
- 新安全测试拒绝宏/外部关系/非法ZIP路径/XML实体声明，保留旧安全renderer默认行为；固定框架不允许未分类WordArt/嵌入对象/数据绑定。

下一步：等当前回归结束后重载空闲API/worker，复用第三轮模型映射刷新renderer .3预览，创建新布局修订与新六文件以补全书签/来源元数据，不覆盖v1文件；随后整理完整REPORT/SUMMARY、Bug/Notion记录。用户解锁后补所有实际页面和WPS步骤。
