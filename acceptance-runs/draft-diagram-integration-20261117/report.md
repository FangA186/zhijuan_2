# 初稿原创配图接入

2026-11-17；DEV-25；main/5dca92db，保留既有未提交现场。

## 实现
沿用真实dsh出题角色和现有确定性scientific绘图器。DraftGeneration新增可选diagrams数据；Agent给出节点关联、顺序和线段/折线/箭头/矩形/椭圆/文字原语，服务端验证schema/坐标/标签/层级/私有标记并渲染PNG，生成可信asset身份。无任意SVG、脚本、网络图片或模型自报路径。顶层paper仍为公开节点，不进入答案字段。

worker调用_checked_payload后在complete_generation事务内保存PNG并登记当前会话registry，与内容版本发布一致。迟到任务拒绝；存储失败不发布；旧版本恢复更新当前可见图片集合。独立GET当前会话图片检查节点归属、版本和字节hash。现有网页files投影接入，图片可点选、刷新恢复；不显示内部node_id。布局/导出任务冻结资产映射，Word支持题干及子题下图片。修复原位包只保留旧源关系、遗漏新media的问题，增加图关系/文件可读检查；图片统计正确登记，质量仍REVIEW而非PASS。生成图片alt保留为替代文字，不印技术图注。

## 验证与证据
- regression-final.log：89 passed、34 subtests，覆盖schema同源、绘图绑定、坏坐标/URL/SVG/私有标签/缺图拒绝、跨会话/不存在/篡改拒绝、Word真实PNG包及安全/旧答案/编号/源框架回归。
- integration-final.log、integration.json：独立diagram_it_* PG schema，使用003/004/009/010/011迁移，仅独立测试schema；无共享生产迁移。真实worker使用FakeRuntime合成响应（1次，无真实模型），完成数据库发布、服务重建回读、revision2恢复；迟到结果拒绝、文件存储失败事务回滚；图片HTTP200、未知图404、远程client403。数据与服务无真实队列消费者。
- browser.json、desktop-0/1.png：1440×1000教师Chrome for Testing，使用隔离PG已保存paper/snapshot回放及真实8017图片HTTP。进入编辑、图片加载320×320、点选选中、刷新仍加载；POST0、pageerror0。页面不展示q3_fig技术ID。此为合成页面契约验收，不是用户真实付费出题APP-E2E。
- synthetic.docx内真实PNG与可信渲染字节一致；项目字体转换synthetic.pdf、word-page-1.png目视检查圆O/直径AB、标签完整，无裁图或技术图注。该合成3题样例不代替用户27题卷打印验收。
- build-final.log前端构建通过；lines-final.log所有维护代码≤200行。deployment.json：共享库无活动/待投任务时重载API/worker，health200。没有修改用户现有试卷、没有补图或重出题、没有发布/提交推送。

## 未测与边界
真实dsh生成diagrams的成功率、图与题意的数学一致性、复杂函数/多图排版、跨平台WPS与整卷教学质量未验收。已有坐标及文件完整性检查不能冒充数学关系证明；原MIN/APP审核、盲解、审批规则不放宽。当前仅初稿生成接入diagrams；既有图片引用和历史无图输出兼容，修改题目后仍需现有版本失效及复核。旧无图试卷不会自动补图。

## 失败记录
首轮端到端测试发现有blip而无PNG media，已修；未删失败断言。独立PG首轮漏004状态表导致初始化失败，补测试schema迁移后通过。合成渲染一度出现内部技术图注，改为替代文字后重新渲染核对。旧BUG-20261116-008双栏转换问题未在本轮解决。
