# DEV-17 当前成品复核（2026-10-23）

结论：44/45为过期检查点。当前同一教师会话v37、学生job v2113仍完成45/45小问、42/42顶层槽；42槽均为REVIEW_REQUIRED，需教师复核。本轮不再修题、重新规划、重建文件或调用模型。既有最终实现和部署已生效，无新增代码修改。

## 本轮现场证据

- API8000/Web3002，local teacher，会话0bda5b49-128a-58fc-ae63-612936d9509e；GET200，workflow completed。snapshot.json保存公开页面数据。
- invariants.json核对同一job、版本、42槽状态、原蓝图哈希1a5fdc342e3da3b51b4f23e62c6491731da541a09a21c54287584001e207d3ee及run_refs哈希保持。原44问未作任何写操作；既有final-rebuild-verification.json保留定向修复后的44问比对。
- 当前READY学生Word/PDF重新经真实文件接口取得，HTTP200及媒体类型正确，与2026-10-22最终验收版逐字节相同。当前文件为current-student.docx/pdf；下载哈希见files.json。本轮还从页面实际再次下载Downloads/学生试卷 (5).pdf、学生试卷 (6).docx，与HTTP文件逐字节相同。
- 当前下载PDF用pdftoppm重新渲染6页，打开page-1.png至page-6.png逐页查看：原双栏题区、页栏、图表、信息栏、页脚及既有两处已批准局部避让保持。q9C、q11透明图、q15图和第4/5页避让均可见。Word字节与原最终版相同；六页Word/PDF同像素证明沿用2026-10-22相同成品验证，本轮未重新渲染Word，不冒称新Word渲染。
- 桌面1280×900实际打开PDF预览、点击下一页；最终实测页码为3，保存pdf-page3.png。浏览器Network.responseReceived捕获文件HTTP200/application/pdf。
- Word预览在390×844实际打开并下载，word-preview-390.png。完整第45题展开有题干和3个公开图选项，图片complete且naturalWidth>0，scrollWidth=390；public-details-390.png保存。只显示公开题面，未展示私有推理链。
- 切回1280并刷新，完成45问保持；console warn/error为空，browser-log.json。恢复临时viewport，保留教师会话页面。
- 真实公开增量验收引用2026-10-22 public-output-report.md与public-stream-observations.jsonl（0→44/61/46等），本轮任务终态无新流，不通过模拟或新模型调用补证据。
- 全预算账本1118 SUCCEEDED、28 UNKNOWN、2 TRUNCATED_OUTPUT、1 INVALID_OUTPUT、1 NOT_DISPATCHED，共1150条，无RESERVED。比2026-10-22最终1148条多2条成功，来源尚未归属，不能据全账本差值推断本卷费用；本job版本及运行引用保持。本轮未清理、归零或重放UNKNOWN。

## 记录与边界

BUG-20261021-010本地FIXED及内容指纹保持；Notion原卡将旧症状标明为历史检查点，并新增本次现场复核，已fetch回读，仍为已修复。本地同步回执更新，不改写已有独立应用验收报告或测试结果。

既有独立报告acceptance-runs/dev17-final-independent-20261022/report.json支持此前实现验收；本报告为当前根代理现场复核，不冒称新独立验收。首次定位页码/展开控件的自动化选择失败后改用实际DOM定位完成验证，不把失败动作当通过。

本轮未变更应用源码，未重复build/单测；既有42项隔离测试、build等证据见最终报告。仅学生卷；答案/盲解/发布和学科正确性未代签。未提交、推送、清理Git。账号剩余最近95%，无低于5%停工条件。
