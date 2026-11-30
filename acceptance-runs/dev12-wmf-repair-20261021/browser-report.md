# BUG-20261021-001 网页复验

结论：WMF/VML来源预处理故障已修复，当前原文件的结构提取链路PASS；原生保真/完整图片理解仍REVIEW，不签整卷90%。

环境：2026-10-21，teacher，本地web3002/API8000，真实Hermes+gpt-6.1-sol。用户原会话61be5b53-fcc5-5400-ad0d-145497b4b058，原DOCX大小1443581字节、SHA5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de。

## 操作与结果

原job f732e47a...FAILED、无run、来源complete=false/error DOCX_IMAGE_UNSUPPORTED，原记录保留。先本地真实10WMF转图、6页/40逻辑图片引用全部保留、无错误，再经独立review重载API/worker/scheduler。重载前running/outbox/reserved均0，旧4条RECONCILING保留。

root通过IAB打开原会话，选择同一原DOCX并@引用，发送“仅解析结构，不生成新卷/答案”的明确复验要求，使用新上传而不改原文件或重发旧run。新template046818d8.../job5739858e...经正常worker完成预处理，随后真实Hermes run_c0dde736...完成结构提取，网页v5显示结构已提取/待补充要求。原失败历史保留，不当新失败。

实际来源包complete=true/errors=[]、6页、40逻辑图片引用含10WMF，全部图片都有pN/rId/ordinal/原图SHA/原件SHA身份，上传字节与原文件一致。40处含同rId不同位置复用，不以39 distinct关系误算。源像素留存不等于模型完整读懂图片。

结构输出2大题、45叶小问、100分；这些为真实模型结构输出，未独立签教学正确性。原生能力客观为STRUCTURE_ONLY：31DrawingML+9VML、9旧对象、配图超12且部分原格式不支持native视觉/回填。模型没有收到截前12张图，不伪称完整图理解。native_binding_proposal=null，保存时受信重算并追加中文未解决提示；job能力报告schema_version1/REVIEW/NOT_COMPLETE，native_layout=null，没有DRAFT_ONLY_READY或学生卷文件。原生编译/完整性/角色守卫未放宽。

页面可见最新结构成功与能力提示，刷新仍保持；console记录另存。浏览器在实际1280×720视口操作，不重复用户免去的完整桌面/390px专项。没有触发生成/答案/盲解/发布。

## 证据与边界

真实新模型1次，预算receipt1055 SUCCEEDED/44336tokens，model gpt-6.1-sol；旧失败job仍FAILED且无run，outbox0/RESERVED0。见live-source-audit.json/live-final-audit.json/browser-before.png/browser-after.png。

37源转换及直接回归PASS、26能力/原native路径PASS、root-regression.log针对保存与修复守卫PASS（组间重叠不累计）、独立24项PASS；构建与200行门禁通过。direct-tests.log保留早期两个不存在测试模块的导入错误，final-tests.log使用实际存在模块通过，不将缺失模块记PASS。

继承既有本机LO/Poppler隔离，未扩网络、文件权限、模型视觉额度，不宣称全主机完全隔离。任何不可信关系、损坏包、转换失败仍失败；未绕过图片完整性。原件未修改，未提交推送。最终保真排版及教学语义是后续独立任务，不能用本次结构成功代替。
