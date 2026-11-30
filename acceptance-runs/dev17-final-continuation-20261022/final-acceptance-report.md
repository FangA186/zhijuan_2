# DEV-17 最终学生卷原版式与网页验收

结论：本次教师本机学生卷流程通过。45/45小问完成，只替换slot015；原44问、原件和原蓝图保持。原双栏、题序、字体、学生信息栏、配图与页脚复刻，另按用户明确授权仅做两处局部避让。题目正确性仍需教师复核，答案、盲解与发布均未执行。

## 实际最终文件与环境

2026-10-22，API8000/Web3002，教师会话0bda5b49-128a-58fc-ae63-612936d9509e，job83f88d68-6d52-4852-a499-4bf6285f7bd7。最终会话v37/jobv2113。安全空窗部署后，教师页实际点击一次“重新生成原版式文件”，v35→36 rendering→37 completed；旧文件期间STALE，最终READY。

实际下载为Downloads/学生试卷 (4).pdf及学生试卷 (5).docx，证据副本final-student.pdf/.docx。SHA256分别：b8b9cda6a5c0dafad45c910eac3f084fd386100c77ac895b7329d94b0949a38a、b622fd33e811a613cd9a9529466a83f19903f78e7af271d26e28ddc88bd8d609。不是旧文件或旧机械报告。

## 最终六页视觉复核

已用pdftoppm渲染最终下载PDF；用documents render_docx.py渲染最终下载Word。首次通用渲染缺CJK字体导致3页缺字，作为失败保留；以项目相同font_environment重渲染到final-word-verified-pages，中文完整、6页，六页像素与最终PDF渲染逐页完全相同。根代理打开全部6张最终Word PNG逐页检查，因此同时覆盖对应PDF相同画面。

| 物理页 | 实际检查结果 |
| --- | --- |
| 1 | 原双栏/标题/学生信息栏、q1–8分布、配图与双栏页脚保持，文字未遮挡 |
| 2 | q9回到左栏、C前缀完整；q11/12在右栏，q11透明图不遮字，q12公式完整；表格不溢出 |
| 3 | q13短式、q15新graph标签清楚，原题区及进入非选择题位置保持，图文未截断 |
| 4 | 用户批准的q18标题/题干/装置上移31.2pt，装置与页脚分离，后续右栏恢复原位 |
| 5 | 用户批准的浮表仅13pt行距及位置补偿，字号/列宽/文字保持，四行完整、表底62.054pt，与页脚有间隔 |
| 6 | 称量图恢复源Y，后续题目/公式图原位，双栏逻辑页脚完整，无新增遮挡 |

源flow32区域、表格cell原页栏与40幅PDF图原页栏通过。源Word42外框/xfrm/crop证明作为局部避让之前的保真基线；最终局部差异和允许区域外像素不变见avoidance报告，不混称最终逐像素复制原卷。原机械gate最终PASS/6页/0错误；两处最终clearance PASS。39图物理检查39/39PASS与最终图内容保持，不单独代替上述视觉。

## 真实浏览器验收

- 桌面1280×900教师页，最终新PDF预览实际打开，下一页到2；输入页码的首次截图尚停2页，未冒称5页，随后点击第5页缩略图实际跳转并保存final-pdf-page5-desktop-verified.jpg。
- 最终Word按钮实际打开“PDF预览：学生试卷.docx”；390×844窄屏可查看和关闭，document.scrollWidth=390；截图final-word-preview-390.jpg。
- 两文件均实际下载；刷新后45问与READY文件保持，未重发任务。空输入发送禁用、文件重建提交期间禁用，完成后可再次显式本地重建。
- 最终console error/warn为空。新鲜Network.responseReceived捕获文件预览HTTP200/application/pdf，见final-network-fresh.json。早期跨reload的事件游标未取得结果，未把空日志当网络通过。
- 已恢复临时viewport并保留教师预览页。
- 摘要/完整题干、选项、祖先材料、可信公开图在1280/390实际展开和加载通过；真实公开输出0→44/61/46及resume7的0→50已观察，明确未通过检查的草稿，未展示私有推理/原始JSON/工具参数。详见public-output-report.md。

## 不变量、检查与边界

final-rebuild-verification.json证明：原44问hash与plan保持；run_refs hash不变；预算总1148、UNKNOWN28以及其他状态计数未因最终文件重建改变。原件SHA保持5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de。旧UNKNOWN和费用记录保留，不重放/归零。

实际42候选/45叶均通过exact student schema，总score_x100=10000；不含private/答案字段；最终Word无宏及私有探针URI。未生成答案/盲解，45问仍REVIEW_REQUIRED，未发布。这是DEV17本机教师学生草稿流程验收，不是学科正确性、生产身份权限或全平台签收。

最新组合42项隔离检查PASS、200行门禁PASS；前端完整内容2项行为测试与build PASS。旧test_activity_stream的output_chunks导入不兼容未测，记录而未扩大无关修改。所有先前绑定/生成/字体/VML/源流试验失败均保留。

用户授权的两处版式例外见docs/decisions/2026-10-22-native-source-collision-avoidance.md。不提交、推送或清理Git。账号收尾最近剩5%，未低于5%；完整交接同时更新。
