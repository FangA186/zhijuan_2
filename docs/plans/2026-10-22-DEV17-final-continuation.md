# DEV-17 45问完成后的原版式继续入口

当前检查点：2026-10-22 16:10（Asia/Shanghai）。任务仍IN_PROGRESS，Bug010仍OPEN。该文件覆盖旧window-transfer中44/45状态；后续以本文件末尾检查点和新证据为准。没有提交/推送/清理Git。

## 已完成和不变量

- 同一教师会话0bda5b49-128a-58fc-ae63-612936d9509e，页面http://127.0.0.1:3002/?session=0bda5b49-128a-58fc-ae63-612936d9509e。
- 同一学生job83f88d68-6d52-4852-a499-4bf6285f7bd7，COMPLETED/v2113，42顶层槽/45小问，全部REVIEW_REQUIRED，10000 score_x100；答案/盲解NOT_RUN，不发布。
- 唯一改动slot015，resume7作者0 run_16b3714cb62d4c7bbe1c5abca6ad4d86一次通过。其余44问candidate hash、原件、原蓝图保持。
- 原件Desktop/九年化学素养（二）——问卷.docx，sha256=5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de；归一化SHA=d1e546fee7ccd2b0ca665a6a61cddddc81bd05c153b18a72123df530a16852b9。
- 原plan4048569b-4beb-4efb-9d7e-24061240d502，hash=1a5fdc342e3da3b51b4f23e62c6491731da541a09a21c54287584001e207d3ee。
- 已安全空窗重载high/精确resume修复；student_author high，gpt-6.1-sol，其他角色xhigh；65536上限和所有严格检查保留。
- resume6失败保留：图标签重叠、非法schema、最后原生failed/max_iterations_reached且输出空material_group_id；未采纳。学生Skill补省略未给可选身份字段/小graph简洁标注，24测PASS后新resume7通过。
- 最新全账本UNKNOWN28，RESERVED0，reservations1148；run_refs hash f2c348100d521258fc6a1a0a10f7ef84f871c96c81892c259f4e33ecab6be864。不能把全账本汇总当本卷费用，不改UNKNOWN，不重放任何旧run。
- 39图当前物理探针39/39PASS，仅证明图形门禁，不代原版式视觉。

## 真页面和文件证据

新45题Word/PDF已从教师页实际下载：Downloads/学生试卷 (3).pdf、学生试卷 (4).docx；证据副本first-completed-student.pdf/.docx。PDF实际翻到2页、Word预览打开成功，但这版视觉FAIL，不能交付为最终合格卷。

逐页失败：q9从源物理page2提前到page1，q11/12从源右栏漂左栏；第二表格窄格4下划线换3行撑高；页脚被通用PAGE/NUMPAGES代替，后几页反复第2页。q11透明白底遮挡已消失、q9C恢复、q15图已可读。

完整公开题面展开已经部署API且在教师真实390×844与1280×900通过：完整题干/冻结选项/父材料及受信公开图，图片加载成功，无横向溢出、控制台error/warn为空。真实公开流观察0→44、0→61、0→46，后来resume7出现0→50；无私有推理/原始JSON/工具参数。旧details只600字的问题已修。message.delta合并时间更新已随worker重载进入resume7。

## 本地排版修复现场 尚未联合部署

1. native_baseline.py已修：无student_section_id时保留源全部节，与native_render一致；3测PASS。
2. native_blank_presentation.py已接native_render：只在冻结response_blank、纯下划线、源单圈号时恢复同一作答空结构呈现；不改44candidate或字体/表宽，23测PASS。
3. native_public_footer.py与native_public_footer_source.py已接native_generated，在lineboxes后：源双栏数值几何/镜像页号1/2、3/4、5/6，卷名只用当前spec.title，源文字/缓存/关系/未知域不透传。DrawingML探针原PDFgate PASS，19测PASS，正文六页像素不变。初次VML幽灵字形FAIL保留，不能用probe.docx/pdf当最终，以drawingml-*为局部通过。
4. native_source_flow*.py已由native_lineboxes复杂文档入口接线，保留source SHA/manifest/profile/structure核验；按冻结源列/题区补流量，不改候选，缺测与表格内部漂移FAIL。早期APPLIED仅首锚点、空facts放行被独立review复现并补负例，不能引用为通过。
5. 当前真实阻塞xml-p70图文段没有URI注释且无exact grid，trial6 FAIL。正在研究严格整段可见glyph单行定位；只有完整唯一且无其它段证据复用时允许作定位，height=None不能用于padding；部分/重复/缺字仍FAIL。未完成时不要部署为通过。
6. native_file_retry.py已支持COMPLETED且render_fit_report REVIEW/accepted=false的原生学生草稿显式本地重建，旧同job文件在重建时STALE；原版本/CAS/冻结/幂等守卫保留，无模型/outbox。7测PASS，API尚需最终联合重载后实际按钮验收。

## 下一步

- 完成p70缺测的可证定位及所有源图/表格行/页栏复核，隔离负例通过后做最新45题纯本地联合渲染；不能放宽gate或改44题换通过。
- 当前没有待生成小问，不要再触发shape repair/蓝图/模型。安全空窗后仅kickstart com.zhijuan.local.api/worker/scheduler（无需再动budget），教师页点击“重新生成原版式文件”。若本地render失败只处理该门禁。
- 下载新文件到全新证据名，核所有页、原题区/配图/页脚、q11/q12/q9C/五修复题、学生安全。实测桌面与390px预览/翻页/下载/刷新/console/network和hash。CUA本轮viewport显式1280×900，结束须reset。
- 对比pre-local-rebuild-invariants.json：run_refs、所有candidate/plan及budget计数不能因文件重建改变。
- 完成后更新Bug010/Notion原卡并fetch回读/mark-synced；更新work/current、新handoff并finish DEV-17。未通过保持OPEN/IN_PROGRESS。
- 账号剩余最近9%，持续检查；低于5%写完整最新状态与剩余步骤后停止。本地渲染可持续，不代表授权无限模型重放；当前不需要再调用模型。

## 证据根与运行边界

主证据根acceptance-runs/dev17-final-continuation-20261022/：completed-generation.json、latest-public-figure-probe.json、public-output-report.md、first-new-file-visual-review.md、current-student-boundary.json、pre-local-rebuild-invariants.json。source-flow试验另见子代理报告；footer-fidelity/report.md及response-blank/report.md。

最新结构化交接progress/handoffs/DEV-17--final-continuation-20261022.yaml。Notion原卡https://app.notion.com/p/400a7a41f60a81e0aab1ecb23fdc4d03：此前检查点已更新回读，但当前45问/本地排版修复的最新内容待再次同步；旧同步回执不可当最新。

当前API8000、Web3002、author8644、parser8645、budget8650。只精确重载com.zhijuan.local.*；勿动旧dev08 API8018/worker，勿运行stop-generation清旧RECONCILING/MQ。所有文件共享main，保留用户及子代理改动；源码各文件<=200行。

## 后续检查点 联合修复已通过机械门禁

source-flow最后32region/所有tablecell/40PDFimage原页栏通过；42Wordframe几何全相同，26项source-flow集成及4项frame针对测试通过。p70采用逐字URI探针并证明像素/文字不变，无需glyph猜高度。本卷glyph_fallbacks=0；p178纯图区用冻结crop+frame唯一匹配证明，源题区内Y差31.2pt公开记报告。联合joint-student.pdf/.docx六页原机械gate PASS、总体REVIEW。独立新组合39项测试PASS、200行PASS。

根代理新渲染joint-verified-pages逐页确认原题区页栏已恢复；仍有源本身的第4页装置图/页脚和第5页浮表/页脚相压，未签最终视觉PASS。已用request_user_input_async请用户选择仅两处局部避让或严格保留源缺陷；未收到答复不得当同意例外。本次是原版式与可读性冲突的新范围选择，不是再次问计费授权。

已无活动/队列/RESERVED空窗联合重载API/worker/scheduler，预算代理未再动；下一步实际教师页“重新生成原版式文件”，只本地成卷，比较1148条预算预留总数及run_refs/candidate/plan保持。之后实际新预览/下载及Notion/finish按结果记录。

### 用户已批准两处局部避让

用户明确答复“允许两处局部避让，保留其余原版式”。不再等待该选择，不要重复询问。新增决策docs/decisions/2026-10-22-native-source-collision-avoidance.md，正在只做第4页标题/装置图和第5页浮表避让，不改字体、45题或蓝图。待本地变体逐页通过后，真实页面只重建文件；不要先把原碰撞联合版当作最终视觉通过。

## 最终状态 本次授权目标已完成

最终教师页v37/jobv2113，45/45学生问完成，只改slot015。原44问/plan/run_refs与预算1148/UNKNOWN28保持。用户批准的两处局部避让已部署且从页面只重建文件：最终PDF b8b9cda6a5c0dafad45c910eac3f084fd386100c77ac895b7329d94b0949a38a；Word b622fd33e811a613cd9a9529466a83f19903f78e7af271d26e28ddc88bd8d609。

实际新下载、桌面PDF翻页与第5页缩略图、Word390预览和刷新/console/HTTP200均已核对。最终下载Word用相同font_environment渲染六页，全部像素与新PDF相同，根代理已打开六页逐页视觉：两处避让清楚，原版式其余范围保持。首次通用Word渲染缺CJK字体的失败保留，已用项目字体上下文修正；不是缺字成品。42项组合单测及200行PASS。最终报告acceptance-runs/dev17-final-continuation-20261022/final-acceptance-report.md。

Bug010已FIXED/本范围PASS，Notion原卡已更新并fetch回读，最终指纹fe8f60f87caffd19439a0de9acc0dd23b9f0f34208a511f916d476f567bb863d。独立应用验收和finish记录门禁收尾中。没有待生成/待排版/待浏览器验证事项；教师学科复核、答案/盲解/发布和Git操作不在本次授权范围。收尾账号剩5%，未低于5%；若以后继续先读最终报告，不重复模型或旧UNKNOWN。
