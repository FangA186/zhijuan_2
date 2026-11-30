# DEV-25 预览状态与下载恢复修复

2026-11-13，main HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879，保留已有未提交修改。

## 复现与根因
上一轮点击可生成下载，但 DraftPrintPreview 的 ready 只保存在 useState：关闭/刷新即丢失下载入口。此前工具面板又只识别 layout.job，不识别PDF/图片生成的 artifacts。修前查源码、当前服务端两份READY文件与上一轮浏览器记录，确认持久数据存在而重开弹窗无对应入口。旧Bug检索命中为Word着色/旧版式闭环，根因不同；新建 BUG-20261113-004，不关闭旧版式未验收问题。

## 修改与影响
统一读取每个格式最新初稿artifact；缺artifact时识别当前内容且renderer有效的Word版式候选。候选明确标注仍需核对采用，不伪装定稿或质量PASS。两个生成按钮继续按用户要求重新生成指定格式并下载；新增已有文件下载与刷新状态入口。
状态覆盖未生成、排队、生成中、失败、过期、结果待核对；后台任务中断不继续宣称处理中。生成中仅轮询GET，关闭即清理定时器。失败/较新版本不回退旧成功记录；评分、内容、服务端STALE、已选绑定过期均拒绝旧下载。生成重试保留初次产物集合，避免幂等响应被当旧文件排除。
直接文件：lib/draftPreviewState.ts、lib/draftPreview.ts、DraftPreviewFiles.tsx、DraftPrintPreview.tsx、useDraftPaper.ts。调用方DraftWorkspaceTools/DraftPaperStage。无接口/schema/依赖/数据库迁移、无生产Skill及模型更改；不改变主要版式策略。回退本轮增量即可，已有文件保留。

## 验证
- 41项前端测试通过：13项预览/状态测试与28项既有编辑/版式/定稿回归（tests.log）。
- 前端build通过，保留既有大包提示（build.log）；200行门禁通过；impeccable机械检测无问题。
- Chrome headless实际1440×1000、390×844，localhost:3000，当前教师真实会话：Word/PDF已有文件均收到成功下载事件，关闭/刷新重开继续显示；窄屏无横向越界。desktop.png/mobile.png，已人工查看截图。
- 实际角色选择审核员/管理员：生成禁用、已有文件可下载；这只验证客户端角色视图，不替代服务端认证验收。
- 浏览器GET响应隔离回放：失败显示服务端原因且无下载；旧content无下载；BUILDING自动GET轮询至READY；Word layout候选回退显示候选说明及下载入口。没有业务POST/模型调用，pageerror=0；browser.json/reference-candidate.png。
- 独立单测覆盖旧分值、STALE、过期renderer、较新失败不落回旧READY、无URL、RECONCILING、定稿与格式隔离。未真实制造生产中断或修改用户试卷。

## 边界
符合当前内容与版本绑定、学生公开初稿、不代替审批、无自动重发和无计费。未重新生成原卷版式、未逐页审核题图/教学正确性、未真实打印；不将历史旧版式OPEN缺陷或整体APP-E2E标完成。此前打印格式选择报告仍适用于生成下载测试，但旧“刷新后无已有下载入口”的实现已被本轮替代。

## 闭环
BUG-20261113-004 Notion原新建卡已回读，内容指纹已登记；Bug check PASS（361条），本轮finish PASS且issues为空。原先失败报告保留。Notion总览/原UI交接与验证卡同步回读，交接222份、Bug361条（330 FIXED/30 OPEN/1 REOPENED）；本轮报告追加原卡，历史全库待补范围不代验。
