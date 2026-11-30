# 新会话交接：修复初稿流程的参考卷版式

交接日期：2026-11-01。用户决定在新会话继续实现；本次只整理交接，没有开始修复下述独立验收发现。

## 一、用户真正要什么

在现有“先初稿、后评分、客户确认、导出”的流程中，保留上传参考Word的主要版式：纸张与方向、分栏、装订线、学生信息栏、标题区、总评分表、大题评分框及作答区域。允许合理字号、间距、换行与少量分页变化，不要求逐像素100%复刻，也不能虚构90%相似度。

现有题目和答案保留，不重新命制整卷。后续单题修改、加分、撤销恢复和重新导出也要保留所选版式。最终教学审核仍由客户完成。

## 二、先读这三份文件

1. 完整实施方案：`docs/plans/2026-11-01-draft-reference-layout-handoff.md`。含问题证据、P0–P5实现路线、L01–L17验收标准。
2. 最新独立验收：`acceptance-runs/draft-reference-layout-independent-20261101/REPORT.md`。结论：完整交付不通过。优先处理F1–F5。
3. 前一实现agent交接：`acceptance-runs/draft-reference-layout-20261101/SUMMARY.md`，并读同目录 `P2-model-binding-integration.md` 和 `P2-native-bridge-compat.md`。这些文件混有早期计划和后续补充，以源码和实时状态为准。

根目录AGENTS、`progress/current.md`和受影响目录规则仍须遵循。现有任务DEV-25保留IN_PROGRESS，不能把局部基础完成标为整体完成。

## 三、当前真实试卷与历史证据

- 仓库：`/Users/fangzengxing/zhijuan_spec_v1_4`。
- 参考原件：`shijuan/高新一小五年级语文试卷(1).doc`。
- 目标会话：`7d194647-93a7-559a-8f5c-3d53af3c348d`。
- 页面：`http://localhost:3000/?session=7d194647-93a7-559a-8f5c-3d53af3c348d`；主业务API为8000，8018为其他隔离环境，勿混用。
- 最后核对：内容v6、评分v5、100分/90分钟；20个顶层题、24个可作答题/小问，独立书写2分；已生成教师答案。
- 现有六文件是旧的标准排版：学生Word/PDF、答题卡Word/PDF、教师答案与评分标准Word/PDF。可下载不代表原卷版式已经修好。
- 原主链路证据：`acceptance-runs/real-paper-browser-20261101/REPORT.md`、`FINAL-STATE.json`、`teacher-source-first.json`、`download-check.json`。
- 此前修复的局部文本替换、多选、表格、作答空间、评分绑定、独立评分教师导出等要保留，不回滚。
- 旧95d6暂停会话、aad4样例会话与目标会话不同，勿重发、修改或清理。

以上是交接时最后验证状态；新会话先只读核对，其他agent或用户可能已产生新修订。

## 四、对方已经实现的部分

- `layout_profile.py`能读取参考DOCX纸张宽高、横竖方向、边距、原生栏数、表格与文本框统计及字体名单。
- `input.py`对可读Word引用profile，相关schema已扩展。
- `docx_helpers.py`会将profile首section几何用于新建Word。
- 新增布局绑定契约、校验函数、native_bridge以及小型原生渲染单测。
- 迁移011相关表/列在本地已存在，独立验收读数据库确认过；不要未经核对重复申请或盲跑迁移。
- 前端新增版式摘要。

独立复跑：84测试、15子测试通过，4项版式前端测试通过，生产构建和200行门禁通过。这些只证明已有用例，不代表完整产品链路通过。

## 五、必须修复的F1–F5

### F1：原模板仍未进入生产导出

`artifact_worker.py:_docx`仍走通用student_docx/answer_sheet_docx；`docx_helpers.py:new_document`仍是空白Document()。native_bridge和layout_binding没有生产调用方。

独立复现：真实源有16张OOXML表（body直接表9张）、4个文本框；将profile传给当前生产渲染函数后，输出只剩新题自身1张表、0文本框。WPS实际看到横向双栏，但装订线、信息栏、评分表、大题评分框全未保留。

需要真正接通：源模板→区域/题组绑定→编译→原生模板渲染→当前会话显式采用新布局→重新确认与文件生成。不能直接改历史冻结spec。

### F2：native_bridge投影丢内容

`native_bridge.py`只遍历section下question节点，material_ids为空，跳过共享材料；answer_space_lines数的是作答区节点数。

真实v6数据复测：两篇阅读8段正文进入桥接结果0段；24作文行变为1行；unknowns仍为空。

这是待接入适配层的缺陷，不代表旧通用学生文件已漏正文。修复共享材料/依赖/图片/正文投影及作答空间，增加完整覆盖校验，不靠后续AI“猜回来”。

### F3：无模板时仍自动选择标准版式

`build_layout_preferences({'template_id': 'reference-but-unreadable'})`未经用户选择就返回standard_draft_v1、A4、1栏、STANDARD_SELECTED。_reference_docx吞掉数据库/存储异常返回None，混淆不支持与读取失败。

需要明确UNKNOWN/UNSUPPORTED/READ_FAILED；只有真实显式选择才能STANDARD_SELECTED。内容编辑和标准预览可继续，但不能无提示降级成原版式定稿。

### F4：无分值初稿不能通过原生契约

桥接将无分值写成score_x100=0，实际public-question schema报“0 is less than the minimum of 1”，且没有unknowns提示。

需要显式无分值渲染契约/投影，保留空评分框，不伪造1分、不沿用旧分，也不放宽旧已评分链路校验。

### F5：字体、多分节、版本与失效不完整

字体只是候选清单，没有实际应用到样式/主题；WPS复测标题仍为MS Gothic并提示缺失字体。仅应用第一个section，不能支持真正多分节布局。

数据库layout/binding列虽存在，生产artifact插入未接这些列，也没有完整绑定持久化与启用操作。目标会话最后核对layout_revision=0、binding_revision=0、绑定记录0条。几何profile哈希不等于内容绑定闭环。

需要完整字体替代与版本、实际section处理、布局/绑定revision持久化、任务与确认绑定、修改后失效及安全缓存复用。

## 六、推荐执行顺序

1. 读取源码及最新状态，运行Bug记忆检索，建立本轮证据目录和影响记录。
2. 先修F2/F4，确保完整公开内容和无分值语义能正确进入模板渲染；不要先花模型调用反复处理不可用输入。
3. 修F3，完成状态与显式策略选择，保留失败恢复。
4. 实现F1/F5的生产任务、模板映射、渲染路由、版本/失效/历史启用。复用已有native能力前做契约适配，不造假旧蓝图/分值/审批。
5. 处理字体和多分节，跑真实原卷无分值→修改→评分→确认→六文件。
6. 按原方案L01–L17验收；另找一份DOCX和图文样本排除写死；提交新的SUMMARY/REPORT给原agent独立复验。

题目与原模板数量可能不同，必须支持容器内动态题块增减，或清楚指出具体不支持点；不能仅按node_id下划线替换连字符、题号或顺序硬凑对应。

## 七、已有独立复现工具与截图

目录：`acceptance-runs/draft-reference-layout-independent-20261101/`。
- `reproduce.py`：读取已有会话快照，转换原DOC、应用profile做本地渲染、检查桥接材料与作答行。无模型调用，不修改数据库。
- `reproduction.json`：完整复测结果，含后补充的16→1表格统计和无分值schema错误。
- `current-renderer-with-profile.docx/pdf`：只为复现问题的本地产物，不是线上新定稿。
- `reference.docx`：本次隔离转换源。
- `wps-current-renderer.png`：WPS首屏实测证据；不是完整逐页通过证明。
- `tests.log`、`frontend.log`、`build.log`、`live-paper.json`：独立测试与实时只读快照。

上轮内置浏览器自动化连接出现browser.user不可用，未完成页面/窄屏全量复验；WPS通过访达选中文件后打开成功。新会话重新发现工具，不将此连接故障解释为业务页故障，也不沿用过期AX索引或临时句柄。

## 八、不要破坏的边界

- 已有大量未提交改动，修改前核对Git，保留其他agent修改；未经明确授权不提交/推送/清库/改历史。
- 用户此前明确允许为跑通本流程调用模型；调用仍限定本任务，遵守幂等、有限修复和UNKNOWN不自动重发，不无限全卷盲试。
- 重启前确认活跃任务，勿中断其他运行。worktree不隔离数据库。
- 内容、图片、答案隔离、版本冲突和未知绑定检查不放宽；不得为了过测试而删除缺失内容。
- 旧会话与旧文件保留；采用新布局需新修订、新确认、新产物ID。
- 学生卷保留参考主要版式；答题卡与教师答案采用各自明确策略，不必伪装成原学生卷复刻。
- 新代码单文件<=200行，按职责拆分；记录Bug、同步Notion、运行project_memory finish。门禁PASS不等于产品验收。

## 九、新会话可直接使用的任务指令

请先阅读本交接、原实施方案及最新独立验收报告。修复F1–F5，接通初稿优先流程的真实参考Word主要版式，不重命当前试卷，不改写历史冻结版本。保留已有修改/评分/答案功能，完成真实页面和WPS对照验证，按L01–L17提交证据；未完成必须列明，不能仅凭单测通过宣布整体完成。
