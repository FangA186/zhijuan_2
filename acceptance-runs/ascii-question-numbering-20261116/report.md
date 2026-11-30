# 题号标点与间距调整及图片诊断

2026-11-16；DEV-25；main/5dca92db，保留未提交现场。

当前初稿27道question、16subquestion、60option、16answer_space，image=0。不是Word漏掉既有image节点。draft-author目前只可引用已输入图片asset，material_understanding/draft_input及worker._role_payload未接通新题绘图结果的资产登记和回填；不声称新流程已经具备原创几何配图能力。未改命题Skill、未调用模型、未补图或重出题。

题号原XML为“1． 题干”，全角句点加单空格导致视觉留白偏大。按本轮要求，原位Word输出主号ASCII句点和一个U+0020；子题号全角括号转ASCII括号，题干前导空白去除；不改存储题干或正文标点。renderer=word-inplace-v1.20261116.2使旧缓存失效。原有不重复编号测试按用户新要求从“1．”更新为“1. ”，保留无numPr及单号断言，不删除安全测试。

before.log反例失败；tests-final.log：63 passed、8 subtests；构建及200行通过。真实1440×1000教师Chrome预览首点1次非模型Word POST，任务dcb326c3-32b8-4e6c-a23d-921d1d9b5a25完成，下载17858字节、SHA一致；刷新再点0POST复用，控制台/HTTP错误0。numbering.json对27主号和16子号逐项断言ASCII标点+恰好一空格通过。没有改题、发布或新增模型请求。浏览器脚本沿用前轮，仅PC。

可视检查：documents render_docx.py初次独立转换缺中文字体（render/页图保留失败）；改用项目现有docx_to_pdf字体配置后4张页图中文正常、题号间距可见符合要求。仍观察到选择题表格在双栏转换中越过栏宽/页面右边界，以及原页码域显示异常；记BUG-20261116-008 OPEN，不能称整卷排版通过。未对WPS实机复验，本轮不交付“打印终稿”声明。PDF与页图仅内部诊断，不替代Word或客户确认。

图片能力缺口与转换缺陷保留待办；本次题号调整完成不代表图文命题、整卷排版或教学质量验收通过。
