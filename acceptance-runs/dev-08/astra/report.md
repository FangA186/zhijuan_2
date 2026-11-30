# DEV-08 Astra 独立验收：第一轮检查点

执行者：GPT-6-Astra，独立于实现代理。日期：2026-10-01。

本轮状态：**FAIL（发现需要修复的生成与解析边界）**。完整任务验收尚未完成，`application_verified=false`。这不是最终应用验收报告，不能登记为 APP-E2E、真实命题完成或产品签收。

## 已执行范围

读取任务计划、AGENTS、当前摘要、变更影响及生成离线报告，独立追踪模板冻结、规划、作者输入、盲解公开输入、复核和受信候选检查。使用合成夹具运行实际 Python 实现，未调用外部模型，未接触常用数据库；本轮对隔离 API 只执行健康 GET，未创建模板或改写当前选择和规格。

命令：`ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python acceptance-runs/dev-08/astra/independent_generation_checks.py`。

## 失败断言

| 编号 | 实际行为 | 预期 | 证据 |
| --- | --- | --- | --- |
| ASTRA-GEN-01 | 模板模式接受 `sections.topics` 中未包含在 `taught_scope.topics` 的数学考点，并生成三个越界题槽 | 未选考点在规划前被拒绝 | `generation-boundaries-initial.json` |
| ASTRA-GEN-02 | 参考卷与教师都选《赤壁赋》，`CHINESE_POETRY_CONTENT` 返回 FAIL | 合法同篇引用不能误判未选择篇目 | 同上 |
| ASTRA-GEN-03 | 同材料组两题交换分值，保持总分并相应更新 rubric，所有结构/槽位/材料检查仍通过 | 每题分值必须与冻结子题一致，变更判 FAIL | 同上 |
| ASTRA-GEN-04 | 同材料组的 short_answer 和 fill_blank 类型交换，所有结构/槽位/材料检查仍通过 | 每题类型必须与冻结子题一致，变更判 FAIL | 同上 |
| ASTRA-GEN-05 | 同大题两个材料组，每组2题，序号得到 `[1,2,5,6]`；后续作文序号为5 | 小题顺序 `[1,2,3,4]`，后续题为5 | 同上 |
| ASTRA-PARSE-01 | PDF 只有卷头、题型题数分值声明和页码，没有题目；解析返回 `complete=true`、`review_items=[]`、空题号覆盖仍 `verified=true` | 仅结构摘要不能当成完整可用原卷 | `parsing-initial.json`、`fixtures/astra-summary-only.pdf` |

前五个断言对应四个根因，已交主代理安排生成代理修复；解析问题已另行通知。独立验收者没有改动产品代码，也没有修改总账或 Bug 记录。修复后需新报告保留前后证据，不能覆盖本轮失败结果。

## 同轮观察

合成缺页 PDF 声明2页、实际1页，解析正确返回 `complete=false` 和阻塞项 `SOURCE_FILE_INCOMPLETE`。合成材料卷的材料子题类型未确认时正确产生 `MATERIAL_SUBSLOTS_UNKNOWN`。这些只验证解析器当前输出，未证明实际确认 API 或浏览器流程通过。

合成 PDF 使用 STSong CID 字体，当前 Poppler 缺 Adobe-GB1 语言映射，视觉渲染空白；pypdf 文字抽取成功。这属于验收夹具兼容问题，本轮未将空白 PNG 当成产品预览通过，也未用它进行浏览器验收。恢复时应改为内嵌可用字体并重新渲染，再用于实际页面测试。

## 未执行与恢复点

主代理要求本轮检查点结束并释放并发位置，以便原实现代理修复。后续仍由 Astra 独立执行修复复测、真实 Hermes 搜索及命题、隔离 PostgreSQL/队列集成、当前选择/旧规划失效、重复键/取消/未知执行、完整上传与确认、学生产物投影，以及桌面和390px窄屏的实际入口/表单/按钮/导航/刷新/网络/控制台验收。

Firecrawl 无服务，备选真实调用尚未验证。真实模型教学质量仍需教师 REVIEW。浏览器被拒的旧 blob 路径没有重试；恢复时只验证新合成文件的受控 HTTP PNG 原件组件。

`generation-boundaries-initial.json` 已记录涉及实现文件的 SHA-256，用于识别本轮被测版本。完整任务最终证据必须在代码稳定后另取快照。
