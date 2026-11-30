# DEV-17 严格原版式网页闭环接手

2026-10-22 检查点。用户明确拒绝规范排版替代；最终目标是在实际教师网页上传指定化学原卷、选择教材/省市、完成原生绑定、复用已完成蓝图、生成无答案学生卷，并预览和下载原版式 Word/PDF。不得用离线原型、构建或单次模型成功冒充网页验收。

## 已完成与证据边界

- 原件 SHA256 `5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de`，原件未改。当前会话 `0bda5b49-128a-58fc-ae63-612936d9509e`。
- 当前蓝图任务 `4048569b-4beb-4efb-9d7e-24061240d502` 已完成；保留其规格、结构和蓝图，不能重新规划收费。
- 初次绑定持久任务、显式 GET 对账、已知失败修复、绑定后复用原蓝图准入已有针对回归；报告在 acceptance-runs/dev17-chemistry-native-web-20261022/bootstrap-report.md。仍缺运行器真实接线和网页验收。
- 科学示意图白名单渲染已有 46 项离线检查；安全边界另经同伴只读检查。不能据此认定化学内容正确。
- 原卷 9 个旧公式对象和 1 张 WMF 的惰性预览转换已有一轮严格机械等价 PASS，保留六页/尺寸/每页文字数；图框外零像素变化、框内固定 1px 双向采样通过。仍须移除文本框编辑缓存并复验；不是原生成卷保真验收。
- 新增运行器/编译器及无损图片联系表正在接线，尚未触发真实 DEV-17 模型或数据库任务。

## 未完成 / 顺序

1. 完成归一化 prepareAPI、移除惰性编辑缓存，严格原/新像素门禁保持。两个 AlternateContent 文本框的 Choice/Fallback 需受信 canonical/mirror 支持，不能双计原子或泄露旧字。
2. 系统学生字段图单独受信处理；40 图全部进入 <=12 张无缩放联系表，保持 <=6MB 视觉传输上限，绝不丢图或放宽未知图片门禁。
3. 完成 NativeBindingRuntime 与 compile_initial_binding 的真实接口联测；源变体 hash、原件 hash、mechanical proof 和快照均保留。现有旧路径兼容。
4. 接教师页面初次绑定、真实阶段进度、已知失败恢复、绑定后从既有蓝图继续生成入口。UNKNOWN 保留，只有 GET 对账，不重发。
5. 活跃任务/预算预留/队列均安全时部署 API/worker；从网页真正点击绑定、学生卷生成、预览下载。逐页核对原版式、配图、题号、父子题顺序及答案排除。
6. 更新 BUG-20261021-010 原 Notion 卡并回读，记录指纹，补实际验收报告、change-impact、handoff；运行记录门禁。不得提交或推送 Git。

## 额度 / 授权

最近检查账号周窗口剩余 **25%**；尚未触及低于 5% 的交接阈值。后续每个实质节点检查；任一窗口低于5%立即更新本文件，写明全部未完项与精确继续步骤。用户有现有 Hermes + gpt-6.1-sol 及修复费用授权；只生成学生卷，不生成答案/盲解/发布。旧 UNKNOWN/RECONCILING 和费用记录必须保留。

## 恢复提示

大量其他未提交修改在 main，HEAD 5dca92d。不得回滚他人修改、强制锁版或放宽安全用例。项目 Python 为 .venv/bin/python。读取数据库前先导入 services.api.settings.settings；本地 HTTP trust_env=False。新源变体保存独立私有资产，不修改 source_bundle/source_revision 或现有蓝图。

## 后续检查点：首次真实绑定已返回、未采纳

第一次真实页面调用 ce5d006e-ae98-4bf1-a1ec-f91e5a4ac4f4 / run_ae23187a6ce941a1a2fc67ce0aa659f0 已知完成且费用reported，候选197 bindings/221 roles被严格编译拒绝（NATIVE_COMPOSITE_SELECTOR_INVALID），任务FAILED。旧结构、spec与蓝图仍原值，未生成试卷，未知运行未重发。

这轮已据真实文件补：圈号跨叶子inline；16段Tab边界及无损mixedrun输出拆分；系统前言8个part（含Tab续段Na）；图片-only选项标签与小写a/b/c；39图各occurrence显示比例（两处crop共享图各自画框）；有限结构编号及项目标记；旧Word缓存页界；从原蓝图生成时job-only native overlay（原plan不改、hash+授权+layout强约束）；旧确认入口不得误重规划。所有模型修复反馈由当前真实源码/持久已知候选重建，不把acceptance诊断当生产输入。

当前源先填能力探针尚待最后缓存页界修复复跑；学生信息栏的原图实际是整体旋转90°，fresh系统栏需同方向/位置，不能直立堆四标签。semantic owner正在补仅规则线几何证明及fresh旋转绘制。之后统一回归/安全空窗重载API+worker+budget缓存，从同一页面的“修复已确认失败的原生绑定”触发新授权task；不是重放旧run。新候选必须完整过编译/元数据/选择题/比例/闭包，再复用已有蓝图42个顶层题槽出学生卷。

下一绑定运行期间可核真实UI阶段/计时、刷新和teacher入口；最终仍须生成Word/PDF、实际预览下载、逐页原版式核对及答案排除。仅离线探针或合成图不能关BUG或声称APP-E2E。

## 10:45 更新（以下覆盖上方尚未接线等旧检查点）

- 归一化、文本框canonical/mirror、系统栏几何证明+fresh旋转输出、无损联系表、字段及图片比例、原蓝图overlay和防重复规划入口均已接线并完成针对离线验证；API/worker已安全重载，教师网页可用。
- 第二次真实绑定 `58bb62ec-0cae-446e-9a2f-ce91da20eb1e` / `run_fea543a13b7443b688b55778e7adb34c` 已知完成且费用reported；仍未采用，失败为 `NATIVE_SEMANTIC_RESPONSE_BLANK_SOURCE_INVALID`。当前唯一候选问题为xml-p86 part1六个ASCII空格被绑定为q15/option/C/1，须模型返回null并移除该role。没有修改或采用持久模型候选。
- 第二次候选同时暴露的公共父题heading/material顺序和父stem合并projection两项检查器误判已修复。仅内存诊断副本去掉上述空格绑定后，完整编译、freeze和全部42个旧蓝图槽投影通过；此探针不是生产采纳或成卷。
- 第三次已从教师页面点击显式修复：`085b0bce-16e3-48ee-9e4d-274f4686be9c` / `run_358a7a04a68d4c71a4d026a6c086e374`，10:45开始，当前RUNNING/parsing。会话v13。必须读取本任务结果，不重复提交；UNKNOWN只GET对账。
- 最新Codex周额度剩余21%；低于5%时立即补写完整交接。
- 下一步只等本次真实绑定结果；若通过，从网页“复用原蓝图，按原版式继续生成”进入student_only 42槽生成。再实际预览下载Word/PDF，逐页检查版式、图片、编号和无答案。不要点击旧确认入口重新规划。
- 真实全流程仍未通过；BUG-20261021-010仍OPEN。Notion上次同步仅到首次失败，须追加第二/三次真实结果并回读。

## 11:12 更新：绑定已完成，已真实启动学生卷，当前继续恢复

- 第三次绑定COMPLETED并保存，会话v14；教师网页点击原蓝图继续生成，job `83f88d68-6d52-4852-a499-4bf6285f7bd7`，student_only42槽45小问。plan/spec哈希不变。
- 前3槽已完成；原第4/5槽response.incomplete（4096上限），第6槽连接未知，job进入RECONCILING。用户在明确重复费用风险提问后答复“我允许你无限次数的调用”。新增显式替代接口分支（默认false），不将旧UNKNOWN改为已结算。真实页面已授权一次替代，旧budget1071/1072/1073仍UNKNOWN，旧run_refs保持。
- 已完成第一次替代循环：第4槽模型完整输出被本地字体不支持U+2082拒绝三次；第5槽16384仍incomplete；第6槽已完成。主动通过既有pause_job暂停到PAUSED，第7槽只标AUTHORING，无run_refs（未进入phase_started，未调用）。当前worker安全空窗重载。
- 新修复：科学图按完整标签选择含字形字体，Arial Unicode可显示化学上下标/中文，缺字仍拒绝。第4槽从原repair2完整输出GET恢复并重新检查，无新模型调用，现REVIEW_REQUIRED。已保留5好槽，唯一FAIL是第5槽，剩余尚未调用。
- 学生作者上限最终65536（16384仍截断，维持xhigh/model/隔离）；原普通角色4096，parser65536。用户已明确授权后续修复调用；没有无限自动循环。`generation_replacement.py`新增PAUSED+无候选恢复，所有原Hermes必须已failed/cancelled，已完成输出禁止直接当未知重发；已failed不完整输出只保留hash审计后明确放弃。旧UNKNOWN预算行不改。
- 已完善已结束学生结果恢复guard：RECONCILING/PAUSED、AUTHORING或作者本地GENERATION_ERROR FAIL；只能原同resume代的持久completed作者run，允许原0..2 repair已知输出，严格重新验证+CAS保存，未知run不修改。原回归+新字体/替代28PASS，frontend buildPASS，200行PASS。
- 下一步：当前教师页刷新后勾选明确放弃未知/失败结果并点“保留已完成题并替代未完成调用”，启动第5题新attempt+其余未调用题。全部生成后仍需实际原版式成卷、Word/PDF预览下载及逐页视觉检查。最终未通过，Bug010仍OPEN。Notion刚同步到绑定成功及首次生成准入，还需更新截断/字体/替代记录。

## 13:xx 最新检查点：已能下载，但真实视觉仍有问题，继续修复

- 任务83f88d68已45/45完成。曾成卷失败NATIVE_PUBLIC_CONTENT_UNMAPPED，实际只有slot_003（页面第3问）和slot_024（第27问）各多一段。补全exact public component closure，checker_version=2；定向修复从页面启动，旧两题revision1已进入append-only generation_job_result_revisions，新revision2通过，其他40顶层槽/43小问hash保持，plan/spec不变。
- 新增generation_shape_repair服务/投影/按钮及native_result_revision事务保存；仅授权定向修复，旧候选/check保留历史，不删除、不跳门禁；旧候选不再进入新题same_paper上下文。原无冻结约束保持旧行为，显式空约束意味着不允许任何新atom。相关39+16项隔离检查通过，单元旧预期明确空约束之前不检查已更正，旧失败日志保留。
- 后续PDF门禁误计两个已验证Choice/Fallback文字框两次。已改只对textbox_mirrors严格内容/几何一致的镜像去重，普通重复文字/缺字仍FAIL；22项PDF/文字框/学生流回归PASS。
- 新增retry-native-files纯本地端点和按钮，从页面点击，job/wf均COMPLETED，Word/PDF READY（学生草稿，不含答案/盲解）。机械PDF PASS、6页；重建前后run_refs、results、budget reservation_count1134完全不变。
- 真实IAB PDF预览打开并翻到第2/6页，Word预览显示同job学生PDF，两个下载均实际落地：/Users/fangzengxing/Downloads/学生试卷 (2).pdf、学生试卷 (3).docx。API/evidence副本为acceptance-runs/dev17-chemistry-native-web-20261022/学生试卷.pdf和.docx。哈希待最终报告核对。
- 用户追加实时UI已实现并真实操作：GenerationLiveFeed在最新对话底部左侧，最近6题/展开全部/单题展开，显示已完成第XX题和省略片段；失败单列；实时区只取当前精确作者run的public文本字段，不公开reasoning/private/原始JSON；真实用时。API新增generation_display，SSE沿用。1280×900桌面无横溢出；默认498px截图可见。仍需390窄屏与reset viewport。
- 当前浏览器变量dev17Tab=browser3 tab7，正处“学生试卷.docx”预览弹窗；8=关闭预览，7=下载原文件（需新AX再行动）。浏览器新句柄dev17VerifiedBrowser，dev17Viewport已读说明，当前override1280×900；set({width,height})/reset()合法，最终必须reset。
- 真实逐页图像在final-page-images/page-1..6.png。**已观察page1和2：新科学图白底覆盖q11部分题干，q12内联化学式图文字太小；q9选项C缺少外部标签。不能标视觉版式PASS，Bug仍OPEN，目标未完成。**原Word格式/6页保留，但图像页归属有漂移，需继续真实视觉核对。
- 下一方向（尚未改代码）：仅原生图输出做受信透明底/最小物理字号排版，保持原Word图框位置尺寸/章节/字体，不能切规范排版。可在render_native_public加可选asset_transform服务回调，native_generated据原occurrence_geometry计算display_extent_emu；已验证scientific公共PNG为黑白/灰，白底变透明不会删除任何墨迹，可对单text chemical_expression在原图框内流式排字保证完整符号序列。另补source-proven option prefix（映射option/C/0，源确有C.前缀时保留），不得给源无标签处臆造。图形排版算法还未落地，先按实际数据验证，不放宽门禁。
- 已量化q4图框68.5×60.8pt等，canvas543×482、字号18/22，实际仅2-3pt；q11 frame165.2×100pt canvas659×399，字号12/13/16；q12小公式frame47.2×14.2pt canvas935×282，文字bbox(97,136,485,162)，font28；另一公式39×20.2pt canvas707×367 bbox(181,177,478,204)，font36。大图q12prompt0frame164.8×95.1pt，canvas674×389，font32，分子图本体正常。
- 图形元数据从services.diagram_assets.ASSET_DIR/{asset_id}.json的spec获取，必须先load_native_diagram_png/diagram_asset_matches验证；生成图不使用原私有源图像，系统学生信息栏单独skip。不得改变存量公共PNG renderer，否则所有已保存asset_id再现hash失效；只在Word原生嵌图resolver后做版本化受信呈现变换，Word图框保持。
- 最新额度17%（used83），仍未到<5%。Notion010同步只到早前绑定/初次生成/字体/未知替代，尚需同步exact closure、PDF去重、UI和真实视觉未过的状态。任务账本/handoff当前比本段旧，交付前更新并finish；不提交推送。

## 换窗口最新入口

用户要求转交其他窗口；最新现场与续跑步骤见 [DEV-17 换窗口交接](2026-10-22-DEV17-window-transfer.md)。已实时核对44/45，唯一slot_015失败、预算RESERVED=0、账号剩余14%。本段覆盖上方过期状态；最终视觉验收尚未完成。
