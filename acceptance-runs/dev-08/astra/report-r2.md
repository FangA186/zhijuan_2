# DEV-08 Astra 独立验收：第二轮及恢复检查点

执行者：GPT-6-Astra。环境：`http://127.0.0.1:8018`、`http://127.0.0.1:3002`、隔离数据库 `zhijuan_dev08_acceptance_20260930`。本报告是进行中的检查点，**完整应用尚未通过，application_verified=false**。

## 已取得的独立证据

| 范围 | 结果 | 证据与边界 |
| --- | --- | --- |
| 第一轮5个生成失败断言 | PASS | `generation-boundaries-astra-r2.json`：禁止未选考点、同篇古诗文合法匹配、逐子题类型/分值冻结、两材料组顺序1/2/3/4。 |
| 摘要与缺页 | PASS | `parsing-astra-r2.json`：摘要不再完整；人工页数确认和分值修正不能绕过缺题干；缺页阻断；正常合成卷仍能解析。 |
| 实际API | 29/29 PASS | `api-template-checks-r2.json`：31省/358城市、真实上传、原件哈希一致、HTTP PNG、无效页422、摘要/缺页/未核对材料槽确认422、旧版本409、非法省市422、Word按附件下载、上传未自动确认。Word输入为最小合成OOXML测试包，未做Office客户端打开验收。 |
| 首轮真实检索 | 无结果路径PASS；成功候选NOT_RUN | `live-search-01-get-182416.json`：API→outbox→worker→Hermes→DeepSeek真实搜索，3次search、5次read、0候选，COMPLETED且明确未找到可核对完整原卷。不能称成功找到试卷。 |
| 幂等 | PASS | 同key、同条件返回同job；同key改条件409。证据 `live-search-01-replay-182213.json`、`live-search-01-conflict-182213.json`。 |
| UI真实搜索、刷新和取消 | PASS（该轮无候选） | job `3a6ec4b7-9f36-4996-aa73-da845f9b684b` 经页面开始、刷新读回同job、UI取消后先RECONCILING再CANCELLED。2次search、3次read、0候选；最终无STARTED/UNKNOWN工具记录。`live-search-02-cancelled.json`。 |
| 刷新不重复提交 | PASS | `chrome-search-02-reload-network.json`：刷新范围内0 POST、21 GET；原current-selection未因检索改变。 |
| 教材、省市与语文草稿 | 部分PASS | Chrome实际选择高一语文真实教材、上海市/上海市；空省或换省清空城市，搜索/下一步禁用；不匹配旧模板不能确认。教师选择《赤壁赋》苏轼与作文要求刷新保留。 |
| 390px交互 | 部分PASS | 实际操作省市下拉框、提示输入、取消后读取、刷新。截图 `chrome-narrow-region-required.png`；尚未覆盖最终材料编辑、生成结果与打印。 |
| BUG009/010 | PASS | 实际更改未提交提示后刷新，原文恢复且0 POST；真实用量只展示数值，`0standard`与`[object Object]`消失。`chrome-prompt-restoration-r2.json`、`chrome-prompt-refresh-network.json`、`chrome-narrow-usage-and-prompt-fixed.png`。 |
| BUG003作者后缀复发 | 修前FAIL；修后独立PASS | 真UI值 `《赤壁赋》苏轼`，修前 `poem-ui-preset-initial.json`，修后 `poem-ui-preset-astra-r3.json`。初次不带作者的fixture通过不能替代此回归。 |

相关13项离线测试也独立执行通过：`tests.test_template_search_structure`、`tests.test_dev08_generation_boundaries`、`tests.test_dev08_generation`、`tests.test_dev08_template_context`。它们没有请求模型，不能替代真实命题。

## 后续复核中发现的问题

- **BUG013 预览**：新合成CID字体PDF的服务端PNG曾HTTP200但全部像素纯白，UI仍启用确认。`preview-blank-evidence.json`、`preview-blank-response.png`、`chrome-cid-preview-accepted.png`。原件有实际题干；不是旧被拒blob，也不是用户私有试卷。实现方正在让已知字体/绘制错误明确失败；需新一轮独立HTTP和UI回归。
- **BUG015 原创性**：逐字复制现代设问“在《赤壁赋》的第二段中……怎样的过渡作用？”被当成古诗文引用REVIEW，预期为复制FAIL。`originality-question-copy-initial.json`。待实现修复后独立复测，合法古诗文引用仍应REVIEW。
- **BUG016 恢复结构**：服务端确认模板变更后刷新，UI显示新模板已确认/已套用，但仍保留旧规格的大题和100分。`chrome-selection-structure-mismatch.txt`。主代理已报告修复，待实际复测。
- **BUG017 第三步编辑**：将材料大题每题1分改为1.5分，会把冻结 `[1,2,1,2]` 覆盖成 `[1.5,1.5,1.5,1.5]`；总分仍平衡，可进第四步，但后端拒绝与确认模板不一致。`chrome-step3-changed-score.txt`、`step3-score-freeze-actual-ui.json`。未点击模型按钮。主代理正在提供明确的结构重新确认入口。

## 恢复时的真实状态

2026-10-01恢复只读核对：隔离数据库只有上述两个检索任务，第三轮尚未开始；详见 `resume-state-20261001.json`。

服务端规格仍是ETag `2`、模板 `811d1aae-8722-4669-938e-d4ca87e95d0a` 版本2、确认 `17e06f21-08e5-4202-9c53-dac8fafe38ba`，16分、30分钟，两材料组各两题加作文。分值 `[100,200,100,200]` 与 `[1000]`，真教材book ID `5f325e4e-50ac-4bf0-948d-00e1adf9b69d`；诗文与作文使用真UI值。证据 `prepared-generation-context.json`。

浏览器本地草稿仍含BUG017故障输入，必须通过修复后的模板恢复/重新确认流程纠正后才可生成。没有规划或生成任务被发起。

## 尚未完成

真实完整候选获得与预览确认、同省差异确认、多图完整流程、最新代码的013/015/016/017独立复测、真实planner/author/solver/reviewer、版本失效与旧规划禁止入队、学生公共产物、共享材料的工作台编辑/预览/打印、完整桌面与窄屏结果页、最终源文件快照均未完成。

Firecrawl无服务，真实备用调用未验证。真实模型输出的教学质量仍需教师REVIEW，不能由任务SUCCEEDED代签。

## 环境与安全记录

本轮IAB不可用，父代理明确允许用Chrome正常HTTP页面继续；Chrome扩展可操作页面。未触发旧被拒的blob，也未绕过文件URL权限或更改浏览器安全设置；上传通过已授权的隔离API，新原件在正常HTTP PNG组件查看。

首个urllib请求受本机系统代理影响得到空502；先只读核对数据库无任务/outbox后，用同key固定本机直连成功准入。没有未知结果下另换key重发。临时字体负例确认仅用于隔离UI测试，随后已切换回有效16分材料模板。

`generation-boundaries-fixed.json`和`parsing-fixed.json`曾由Luna运行，归为实现自检；Astra独立结果使用带`astra-r2`/`astra-r3`名称的文件，不混淆执行者。第一轮报告与全部失败证据保留。
