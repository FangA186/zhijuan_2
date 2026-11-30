# 参考版式衔接独立验收报告

日期：2026-11-01；对象：`docs/plans/2026-11-01-draft-reference-layout-handoff.md` 与开发交接 `acceptance-runs/draft-reference-layout-20261101/`。

## 结论：不通过完整交付验收

P0/P1及部分P2基础有实际实现，横向、375.06×260mm、双栏和边距能够读取并用于空白文档重排。但当前生产导出没有接入原卷模板绑定，不能交付“主要版式保留”。开发SUMMARY自己也明确列出P2/P3/P4/P5未完成；不能将这些基础工作描述为整项开发完成。

本轮没有修改业务代码、迁移数据库、改会话或重发模型。新增的文件仅为验收脚本、报告与本地复现产物；原内容v6/评分v5及此前六文件保留。

## 独立执行结果

- `.venv/bin/python -m pytest tests/test_draft_*.py tests/test_cached_teacher_source.py -q`：84 passed、15 subtests passed。
- `node --test tests/frontend_draft_layout.test.mjs`：4 passed。
- `apps/web` 的 `npm run build`：通过（体积警告保留）。
- `tools/check_code_lines.py`：0超限。
- 实际API读取：7d194647会话仍为standard_draft_v1/A4/1栏，内容v6、评分v5。数据库layout_revision=0、binding_revision=0、该会话绑定记录0条；既有artifact布局/绑定字段为null。没有追改历史是正确的，但也没有提供本轮启用参考版式的可验收闭环。
- 将真实原DOC隔离转换，抽出profile；复制当前已生成内容和评分到本地测试输入，调用**现有生产student_docx函数**，生成current-renderer-with-profile.docx及PDF。没有替换线上文件，也没有伪造绑定记录。
- 本地输出宽高375.06×260mm、原生2栏；原件含16张OOXML表（python-docx直接body tables计9张，差异来自容器内表），输出仅1张新题自身的表；原件4个文本框，输出0个。
- 在WPS真实打开该本地输出，第一页可见横向双栏，但装订线、姓名信息栏、总评分表、大题评分框没有保留；标题字体显示MS Gothic，底部仍提示缺失字体。WPS显示6页；这里只检查了足以证明不通过的首屏，没有声明逐页通过。证据wps-current-renderer.png。
- 本轮浏览器自动化连接返回browser.user不可用，已尝试文档规定的恢复方式仍不能读取页面，故浏览器入口/窄屏/角色完整复验为NOT_RUN；没有以API读取冒充页面验收。核心失败可由源码、真实数据投影和WPS复现独立确定。

## 必须修复的发现

### F1 / P1：生产导出仍未调用原卷渲染

位置：`services/draft_first/artifact_worker.py:52`；`docx_helpers.py:72`。

`_docx`仍只调用通用student_docx/answer_sheet_docx；new_document仍调用空白Document()，只应用profile首section的几何信息。native_bridge、layout_binding没有生产调用方。手写两段源文字的native单测只能证明底层函数可工作，不能证明参考模板已接入应用。

影响：即使新建会话识别出reference_major_layout_v1，生成结果仍缺原卷主要框架，且界面可能标为“参考卷版式”。本地复现16张源表→1张新题表、4文本框→0，WPS截图直接确认。

修复：实现参考版式任务准入、语义区域绑定、映射编译、学生导出路由和历史会话显式启用；冻结源模板和绑定版本，只有真实映射通过才声称原模板输出。不要只改方向/分栏默认值，不直接改当前冻结spec。

验收：通过实际页面在当前内容v6上启用参考版式，生成新版本文件；原卷/新版Word在WPS及PDF对照，装订区、信息栏、评分表和大题框均可追溯。

### F2 / P1：native_bridge丢失共享阅读材料，作答空间严重缩水

位置：`services/draft_first/native_bridge.py:82`、`:55`、`:59`。

只遍历section下kind=question节点，跳过共享材料与其正文；material_ids始终为空。answer_space_lines使用answer_space子节点数量，而非实际行数/高度。当前真实数据：8段共享阅读正文在桥接结果中保留0段；作文24行变成1行；unknowns仍为空。

这是**待接入原生渲染的桥接层**缺陷，不表示此前已经下载的通用学生卷缺少阅读材料。接入前必须修复，不能把“后续AI绑定会处理”作为隐式兜底。

修复：明确投影共享材料、正文、题目依赖、资产和作答区域；若通过另一个public_context/assets通道补充，必须有实际生产构造调用与全内容覆盖校验。任何未投影的必需节点应产生阻断诊断。作答区保留文本/行数/高度，而非数节点。

验收：同一真实卷两篇阅读正文完全保留，24作文行不缩水；增加共享材料、图片和嵌套复合题测试。检查节点覆盖而非只验证public-question schema。

### F3 / P1：未读到原生模板时仍自动标记STANDARD_SELECTED

位置：`services/draft_first/layout_profile.py:173`；`input.py:_reference_docx`。

`build_layout_preferences({'template_id':'reference-but-unreadable'})`无需任何用户选择参数，就返回standard_draft_v1/A4/1栏/STANDARD_SELECTED。说明文字写“按用户显式选择定稿”，但没有相应选择事实。_reference_docx又将数据库/存储异常吞掉返回None，转换失败、存储故障、PDF源等都进入这一分支。

影响：原来“未知→默认”的问题仍存在，只是加了说明和状态名称。PARTIAL/NOT_DETERMINED也未见最终原版式输出准入检查。

修复：区分UNKNOWN/UNSUPPORTED/READ_FAILED与用户确实选择STANDARD；只有明确选择记录才能STANDARD_SELECTED。内容初稿可继续，标准预览必须明确标识；参考版式文件未就绪不可假成功。数据库和存储异常保留诊断。

验收：用读取失败/非原生源场景走页面，未经用户选择不能标“已选择标准版式”，也不能作为参考版式成卷完成。

### F4 / P1：无分值初稿仍无法通过原生桥接契约

位置：`services/draft_first/native_bridge.py:44`。

无评分时桥接返回score_x100=0，实际用public-question schema检查首题报“0 is less than the minimum of 1”，unknowns仍为空。开发兼容表承认这一点，但该环节是初稿优先流程的核心，不是可留到完成后的边角事项。

修复：设计显式无分值投影/渲染模式，保留题框但不填原分；不得伪造1分满足schema，不得沿用旧卷分，也不要放宽旧已评分链路校验。为新模式建立对应契约与兼容测试。

验收：通过页面先生成无分值参考版式初稿，再加分、重新定稿；内容和主要版式不变，原卷旧分不泄漏。

### F5 / P2：字体与版本接线未完成

`fonts.aliased`只是候选名单；当前导出没有把这一映射应用于原包和样式/主题。WPS实际标题仍为MS Gothic并显示缺字体。_apply_layout_profile只应用第一个section，不能作为多分节保真实现。

数据库新增列及绑定表虽已存在，但新artifact INSERT未写这些列，检索也找不到生产绑定记录读写入口。input只冻结一个layout指纹，不等于版式/绑定修订、确认和缓存失效闭环。profile的revision固定1，时间参与hash；稳定几何身份与提取事件身份宜分开处理，避免同源重提取无意义换版。

修复：落实字体替代与主题/eastAsia等配置、真实多section策略；实现布局/绑定修订持久化、任务指纹、确认与失效。不得将填列或自算hash当成真实绑定证据。

## 不应宣称通过的项目

L01部分通过（几何读取）；L02失败（非显式STANDARD_SELECTED）；L03原生输出未接入；L04/L05未完成；L06–L08原生编辑闭环未完成；L09失败风险已复现（桥接材料/空间缺失）；L10失败（WPS字体及主要框架）；L11/L12未完成；L13/L14未独立验证；L15仅旧会话读取兼容；L16没有新的原版式六文件；L17浏览器未验证。

## 给实现agent的下一轮顺序

1. 先修桥接的完整内容与无分值契约（F2/F4），确保信息不丢，别先花模型调用费反复绑定。
2. 修复真实状态和显式标准选择（F3）。
3. 接通真实源模板、绑定任务、编译、原生渲染、版本失效及当前历史会话启用（F1/F5）。
4. 应用字体方案；在同一真实卷上跑无分值→改题→加分→确认→六文件；以WPS对照为完成门槛。
5. 新建下一轮证据目录；修正SUMMARY中“未执行迁移/已执行迁移”“无需结构桥/还需结构桥”的混杂描述；交付实际状态，不把计划当成果。

本轮验收已足以判定不能签收。没有执行无意义的真实模型绑定重试，没有改动用户现有试卷；未完成浏览器/WPS全量用例不能算PASS。
