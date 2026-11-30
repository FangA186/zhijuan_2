# DEV-25 空白版式模板题量修复验收

2026-11-03；本次缺陷修复结论：PASS（空白用途、题量/分组与页面行为）。不是教学审核或最终文件签收。

## 复现与根因

会话bef17f72-e5b6-551b-b199-3484159eba3f上传的Word仅有标题、390×270mm横向双栏、24题/8题的卷头说明、1.与25.占位项及不完整示例设问。解析把两项当作q1和q25；新增参考合同又冻结成两个题槽，导致v1/v2只出2题并出现“参考契约不允许增题”的PARTIAL警告。

## 实现

- 确认页新增“参考文件用途”，教师明确选择已有试题参考或空白版式模板。默认保持已有参考行为，不猜测文件用途。
- layout_only仅保留布局上下文，reference_contract为空，作者payload不再包含两个占位题的reference_structure；旧结构本身不改写。实际未读页面仍阻断。
- 新卷题量补充以独立confirmed-layout-requirements来源冻结，最高6000字；原教师原话和补充资料完整保留，明确本次确认优先，不覆盖旧消息。
- 原Word纸张/分栏/profile读取继续执行。未改导出器、字库策略、模型供应商、评分与审批边界。

## 用户确认与真实生成

用户确认25道单选＋6道主观（26—31），3道独立＋3道同主题不同材料。已在真实Chrome确认页填写：1—25单选；26—28独立；29—31同主题、三份不同材料、不同方向设问；保留100分及其余原要求。实际点击“生成新初稿”，没有通过SQL灌题或改写旧稿。

真实任务47ff0520-1ecb-4844-ace9-7f39ea150d59于20:25:30创建、20:29:02完成，1次作者尝试，生成内容版本3。

- 31个question，编号1—31连续；前25题每题4选项，共100选项；后6题无选项且均有答题区。
- 第26、27、28题各自独立材料；第29题前有共同主题段落，29、30、31题材料和设问分别不同。
- 页面已消除“仅两个题槽”的未完整警告，显示可编辑初稿。实际点选第29题，顶部显示对应选中状态；点击重新读取后仍为版本3。
- 数据库保留v1=2题、v2=2题，新增v3=31题（history-preserved.json）。

## 页面与回归

Chrome localhost:3000，教师真实点击用途选择、要求填写、生成、点选题目、状态刷新；审核员视图用途/生成禁用。390×844检查innerWidth与scrollWidth均390，已恢复教师和桌面尺寸。控制台读取无error。图见browser-layout-only.png、browser-readonly-narrow.png、browser-generated-v3.png。

backend.log：24 passed、9 subtests；frontend.log：8 passed；build.log构建通过；lines.log无超过200行文件。输入隔离检查input-check.json，真实请求generation-admission.json，最终generated-verification.json。

## 明确未签收

新稿虽标为EDITABLE_DRAFT，但没有经过答案、评分、教材逐项核对及官方媒体出处审核。生成文本含“天津某校”等情境，未提供可核验出处，不能宣称已满足“出处一定是官方媒体”。这项内容质量缺口必须在定稿前处理。

本次未改变渲染代码，没有重新导出Word/PDF或WPS验收；不能把页面题量通过称为最终印刷文件通过。此前宋体PDF阻断未解决。

上一项错误反馈修复单独见../parser-error-feedback-20261103/REPORT.md。其扩展回归存在既有语义profile v2/v3断言失败，未掩盖。未提交/推送Git。

记录门禁finish为PASS，DEV-25仍为IN_PROGRESS。两条Bug已Notion回读同步；交接为progress/handoffs/DEV-25--blank-template-and-feedback-20261103.yaml。
