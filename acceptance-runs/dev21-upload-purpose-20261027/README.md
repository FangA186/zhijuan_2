# 参考卷用途被对调导致结构解析失败（2026-10-27）

会话 `34f47b95-dd72-5241-b825-1804b9482483`，v3。

## 现象
页面显示「参考卷结构解析失败 · 待修复」，任务错误为 `HERMES_OUTPUT_INVALID:TemplateStructureV1:ValueError`。
模型输出 941 字符，`sections: []`，并写明：
> The designated source is an exam-instruction document and syllabus outline; it contains no actual exam sections or questions to structure.

## 根因
上传时两份附件的用途被默认规则对调了：

| 文件 | 实际用途 | 当时用途 | 页数 |
| --- | --- | --- | --- |
| 长郡中学…语文试题_解析版_(1).docx | 参考模板 | 补充资料 | 39（转换后） |
| 试卷说明.docx | 补充资料 | 参考模板 | 2 |

模板源 bundle 只有 2 页（试卷说明），模型按“说明文档”正确返回空结构；这是用途错误，不是模型或文件损坏。
旧默认规则是“第一份 DOCX 当参考卷”，附件选择顺序一变就会对调。

## 修复
1. 前端默认用途改为按文件名语义：`说明/要求/大纲/细目/评分标准` 视为补充资料，优先选 `试题/试卷/真题/模拟/…` 作为参考卷；用户显式选择仍优先。
2. 空结构改为专门错误：`EMPTY_SECTIONS`，页面提示“可能把试卷说明、考试大纲或答题卡设成了参考卷，请核对附件用途后重新解析”，不再只给笼统格式错误。

## 验证
- 用「可用操作 → 编辑要求与材料」对调两份附件用途并重新解析：会话 v6，结构 3 大题 / 21 小问，150 分 / 150 分钟，`ready_for_input`。
- 本次重解析计费 1 次：122,706 tokens（input 110,098 / output 12,608）。
- 单测：`tests/frontend_upload_purposes.test.mjs` 4 项、`tests/test_workbench_structure_contract.py` 2 项通过；`tsc`/`vite build` 通过。

截图：`reparsed-session.png`；失败模型输出与页数：`evidence.json`。

## 第二次失败：上游流未返回终态（2026-10-27 21:20）

会话 `54d2fb1a-ba59-538d-8c07-790837e98b4e`，v3。这次附件用途是正确的（长郡=模板、试卷说明=补充资料），
失败原因不同：解析 run `run_e7486c66…` 以 `failed` 结束，服务端错误为
`Codex Responses stream did not emit a terminal response`，没有 output、没有 usage。

- 任务错误码 `HERMES_RECONCILED_TERMINAL`，此前页面映射为空，只显示“参考卷解析失败 · 待修复”。
- 已补映射：“上游解析调用已终止且没有返回内容（网络或服务中断）；原件与要求已保留，可重新解析。”
- 用「编辑要求与材料 → 保存修改 → 确认修改并重新解析」重试：新任务 `847bd6a5…` 成功，
  会话 v6、3 大题 / 22 小问、150 分 / 150 分钟、`ready_for_input`；重试计费 121,100 tokens。
- 记录：`retry-terminal-stream.json`、`session-54d2fb1a-retried.png`。

## 流程收敛（2026-10-27 晚）

- 页数核对改为程序自动：源 bundle 完整时 guidance 返回 `source_completeness={complete:true,pages:39}`，
  表单不再渲染复选框，显示“系统已核对：参考卷 39 页完整”；提交路径在 bundle 完整时同样自动确认。
- 按钮按步骤出现：要求确认前右侧只有“任务状态/出卷要求/文件与版式”三个图标；“可用操作”只在有活动任务、
  失败重试或已确认后的版式动作时出现；“模型原始事件”只在有原始数据时出现。材料编辑入口移入要求面板的文字链接。
- 状态卡直接写出缺项：当前会话只剩“目标省市”，按钮为“补全 1 项并开始生成”。
- 证据：`final-one-click.png`、`final-requirements-autoack.png`；回归见 BUG-20261027-009。

## “暂无可用教材”再次出现（2026-10-27 22:18）

会话 `54d2fb1a` v10：册次显示“上册”，教材区报“暂无该学科、年级或册次的可用教材”。

根因是三个环节叠加：

1. 提交要求时把“选择性必修 上册”归一化成了“上册”写进规格；
2. 课程教材检索只做 term 精确匹配，“上册”匹配不到“选择性必修 上册”；
3. guidance 又用规格里的短名覆盖了从《试卷说明》推断出的全名。

修复：检索改为 term_key（忽略空格与“选择性必修/必修/选修”前缀）；提交保留带前缀的册次；
guidance 在册次只有上/下/全册时用说明范围的全名覆盖。修复后该会话册次恢复“选择性必修 上册”，
教材自动选中，缺失项 0、提交按钮可用。截图 `term-fixed.png`，记录 BUG-20261027-010。
