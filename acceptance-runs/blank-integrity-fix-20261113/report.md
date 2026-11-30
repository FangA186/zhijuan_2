# DEV-25 留白完整性检查修复与真实重建

2026-11-13，main，保留既有未提交修改。用户授权修复真实渲染失败；沿用先前真实映射，无新模型调用。

## 根因和修复
blank_answer_space删除作答区标签而template_quality.fragments仍要求标签文本，导致word_quality拒绝8个留白节点。新blank_space_contract统一判断：仅独立标签/纯横线节点可转换；题面、带语义说明和编号填空保持文本检查。Word及PDF质量流程对每个纯留白检查唯一书签、逐行空白段落、至少18pt高度、无文字/图片/横线/隐藏run、不得跨入其他节点。绝非简单跳过内容检查。renderer升级20261113.2。
打印referencePrintPreview优先使用rebuild_available的同版本映射，避免重复模型请求。相关schema、数据库、模型Skill与权限不变。

## 验证
11项后端测试与6项前端测试PASS；前端build PASS（既有大包告警）；200行检查PASS。负例覆盖缺行、缩小高度、混入横线文字、真实语义文本缺失、正文不豁免。浏览器使用电脑插件实际点击Word预览，经历本地API旧版本缓存及监听服务重启短暂断连后，最终下载记录显示新版docx 16.5KB完成。
重建任务c7e68254-7b01-4552-8da1-12d84eb03aee COMPLETED，renderer_current=true，reuse_proposal=true，attempts=[]。两个文件真实GET200，rebuilt.docx/rebuilt.pdf已保存；内容v1不变、未采用版式/定稿。
原映射任务49784425-0e9d-4fee-b7c3-5c4c8456695e的模型结果复用；中间本地重建f19a71a8同样零模型。未调用模型修订题目。

## 剩余质量边界
Word缺失节点为空、纸张分栏保留，留白通过。PDF共6页，服务器渲染参考文件也是6页（不是用户WPS的4张）。PDF检查FAIL：q25/q26，pypdf把视觉AE⊥CF/AE⊥CD提取成AECF⊥/AECD⊥。第5页已用pdftoppm渲染并人工看图，符号位于正确位置；未放宽检查或更改PASS。新增BUG-20261113-006 OPEN。缺宋体/楷体/黑体字体替代警告保持。未逐页完成全卷视觉与WPS审核，不声称整体APP-E2E或主要版式签收。

## 恢复
回退本轮blank_space_contract、blank_answer_space、word_quality、template_quality、referencePrintPreview及renderer增量可恢复；不删除历史候选与文件。真实留白修复证据替代前轮仅离线通过结论，旧失败保留。
