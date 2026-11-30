# DEV-17 额度低于5%的完整收尾交接

2026-10-22。最新账户工具usedPercent=96，剩余4%；目标已经实际完成，现仅写此收尾记录并停止，不继续实施或调用模型。

## 目标与结果

完成同一知卷DEV-17教师会话的45问原版式学生卷；只定向修slot015，原44问、原件和原蓝图保留；不接受规范排版替代。已完成题干摘要/完整学生题面展开/真实公开增量验收，不展示私有思考链。用户另明确批准“允许两处局部避让，保留其余原版式”，只处理第4页装置图和第5页浮表与页脚相压。

工作项DONE；BUG-20261021-010 FIXED、PASS（本次原版式范围）。独立应用review /root/deployment_audit实际PASS；原project_memory.finish DEV-17 PASS、issues=[]。这不是教师学科正确性或发布批准。

## 当前现场身份

- 仓库/共享main：/Users/fangzengxing/zhijuan_spec_v1_4；未提交/推送/重置/清理Git，原有大量改动保留。
- 页面：http://127.0.0.1:3002/?session=0bda5b49-128a-58fc-ae63-612936d9509e；教师预览页已保留，临时viewport已reset。
- 会话v37；job83f88d68-6d52-4852-a499-4bf6285f7bd7 COMPLETED/v2113，42顶层槽、45小问，10000 score_x100，全部仍REVIEW_REQUIRED。
- slot015成功run_16b3714cb62d4c7bbe1c5abca6ad4d86（resume7作者0）；其余44问hash完全保持。
- 原plan4048569b-4beb-4efb-9d7e-24061240d502；hash1a5fdc342e3da3b51b4f23e62c6491731da541a09a21c54287584001e207d3ee。
- 原件Desktop/九年化学素养（二）——问卷.docx，SHA5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de；归一化SHA d1e546fee7ccd2b0ca665a6a61cddddc81bd05c153b18a72123df530a16852b9。

## 实际最终交付物

教师页只点击一次本地“重新生成原版式文件”，v35→36 rendering→37 completed，旧同job文件STALE→READY，没有模型/outbox新提交。

最终文件证据目录：/Users/fangzengxing/zhijuan_spec_v1_4/acceptance-runs/dev17-final-continuation-20261022/

- final-student.pdf，真实下载Downloads/学生试卷 (4).pdf；SHA b8b9cda6a5c0dafad45c910eac3f084fd386100c77ac895b7329d94b0949a38a。
- final-student.docx，真实下载Downloads/学生试卷 (5).docx；SHA b622fd33e811a613cd9a9529466a83f19903f78e7af271d26e28ddc88bd8d609。
- final-rebuild-verification.json：当前任务、文件hash、完整最终render report与不变量。
- final-word-verified-pages/page-1..6.png及final-pdf-pages/page-1..6.png：实际最终下载文件渲染；Word使用项目相同font_environment，全部6页与PDF逐像素相同，根代理及独立reviewer均实际看过六页。
- final-word-pages是首次通用renderer缺CJK字体的失败（3页），绝非最终Word缺字，已明确保留，不得误用为最终图。

## 已验证行为

原双栏、题序、学生信息栏、原题区/配图和双栏逻辑页脚恢复；q9C完整，q11无白底遮挡，q12公式完整、物理标签门禁至少6pt，q15新graph可读；39图物理检查39/39PASS。源flow32region、42Wordframe/crop/xfrm受信绑定；两个许可例外另有审计，避免把中间几何证明冒称最终全像素复制。

第4页q18整体上移31.2pt并补偿后续右栏，第5页浮表13pt行距及原top补偿，字号/文字/列宽保持；装置图底54.754pt、表格底62.054pt，均与页脚分离。第6页称量图恢复源Y，其余38图位置不变；局部许可区域外像素不变。

真实教师页面桌面1280与窄屏390：新PDF预览、下一页到2、点击第5页缩略图，Word预览与关闭、两个实际下载、刷新保持45问/READY、控制台error/warn空、HTTP200/application/pdf均有证据。窄屏scrollWidth=390。最终截图final-pdf-page5-desktop-verified.jpg、final-word-preview-390.jpg；网络final-network-fresh.json。

摘要/完整题干、选项、祖先材料与公开图实际展开；图片加载、390/1280无横向溢出通过。真实公开文本0→44/61/46、resume7的0→50已观察；未输出raw JSON、private/reasoning或工具参数。

42项最新组合隔离测试PASS、前端2项行为和build PASS、200行门禁PASS。旧test_activity_stream导入output_chunks不兼容未执行，已记录，未扩无关修改。

## 费用与未知边界

最终本地文件重建前后run_refs hash保持f2c348100d521258fc6a1a0a10f7ef84f871c96c81892c259f4e33ecab6be864；预算总1148及UNKNOWN28、SUCCEEDED1116、TRUNCATED_OUTPUT2、INVALID_OUTPUT1、NOT_DISPATCHED1不变。全账本汇总不能当本卷调用数或费用；旧UNKNOWN/旧费用全保留，未重放/清零。当前没有待生成小问，不要再次触发模型或蓝图。

## 记录、代码与恢复入口

- 最终人读验收：acceptance-runs/dev17-final-continuation-20261022/final-acceptance-report.md。
- 独立应用验收：acceptance-runs/dev17-final-independent-20261022/report.json；实时GET会话/两文件、hash与六页视觉独立复核，受测1399文件快照。
- 原finish PASS：同目录finish.json；此前本轮final-finish.log是历史记录解析失败，保留。
- 结构化最新交接：progress/handoffs/DEV-17--final-continuation-20261022.yaml；work DONE，current由工具生成。
- Notion原卡https://app.notion.com/p/400a7a41f60a81e0aab1ecb23fdc4d03 已已修复、正文更新并fetch回读；本地同步指纹fe8f60f87caffd19439a0de9acc0dd23b9f0f34208a511f916d476f567bb863d。
- 已落主要修复：student_author high与精确resume恢复；generation_display/public_text_stream完整安全公开投影；student Skill可选身份字段；native_baseline/lineboxes/source_flow及私有无损probe；native_blank_presentation；native_public_footer；native_collision_avoidance；native_file_retry已完成草稿纯本地重建。相关测试与决策均保留。
- 联合API/worker/scheduler精确重载已完成，budget早期high重载后未再动；勿动dev08旧实例/MQ，不清旧RECONCILING。

## 后续与未做项

本次授权目标没有待做事项。教师学科复核、答案/盲解、发布、生产身份权限和Git提交/推送未授权/未执行，不能当已通过。

任何后续实质改动会使源快照与独立验收过期，需新证据。当前独立报告放外置目录以免受测source_files包含报告自身造成hash自引用；没有修改finish门禁。后续finish输出也放外置目录，勿截断被既有source snapshot覆盖的旧本轮日志。原件、旧失败版、旧UNKNOWN记录和本次全部失败试验均保留。
