# 变更影响

任务DEV-25，功能FEAT-DRAFT-FIRST/FEAT-REFERENCE-LAYOUT/FEAT-DOCX/FEAT-EXPORT。
直接变更：template_line_grid.py、template_typography.py、layout_versions.py；新增test_template_line_grid.py。前轮未收尾实现涉及格式schema、定稿对话、模板固定字段、英文排版、页脚和PDF密封提示；本轮定向回归覆盖这些调用方。

影响：参考Word生成正文的默认行高及预览缓存版本。Word/PDF使用同一显式段落间距。无迁移，无新增模型费用，无权限扩展。显式格式、题目、分值、图片公式自动高度、学生公开投影保持；权限、版本失效回归通过。

验证见report.md、tests.log、files.log、browser.log。尚未保证跨引擎每个分页点一致；缺原字体继续给出警告。

失败尝试：只去掉docGrid得到8页，未采用；仅字体替代得到10页，未采用；本次按模板原linePitch固定正文默认行距得到6页。未通过缩小字体、删答题线或删内容凑页数。
恢复：只撤回本轮新增行网格调用与版本号，保留用户及前轮修改，再本地无模型重建。
