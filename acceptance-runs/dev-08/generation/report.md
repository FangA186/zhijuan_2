# DEV-08 生成后端离线集成报告

状态：`OFFLINE_PASS`。执行时间：2026-10-01（Asia/Shanghai）。此报告只记录离线契约与调用链验证，不代表真实检索或真实命题验收。

执行命令：

```bash
.venv/bin/python -m unittest tests.test_dev08_generation tests.test_dev08_template_context tests.test_template_search_context tests.test_spec_service tests.test_blueprint_engine tests.test_contracts tests.test_planner_agent tests.test_generation_pipeline tests.test_review_workflow tests.test_validators tests.test_diagram_assets tests.test_topic_diversity tests.test_workflow_safety_closeout tests.hermes_adapter_cases_2 tests.test_regions tests.test_template_search_routes tests.test_deepseek_template_search tests.test_template_secure_fetch tests.test_template_parser -v
.venv/bin/python tools/check_code_lines.py
```

结果：128 个测试通过；代码行数检查通过，没有超过 200 行的维护文件。模板/地区/搜索边界测试使用假存储或 mock；DEV-08 纵向用例通过 fake Adapter 跑过“冻结模板 → 规划 → 阅读材料组/作文命题 → 盲解 → 受信检查 → 复核”。未调用外部搜索、DeepSeek 或真实 Hermes。

本次离线断言覆盖：旧字符串地区规格仍可读取但不能进入新规划；省市代码版本与模板确认引用冻结在 plan hash；确认指针变化后旧 plan 在规划、确认和命题准入前被拒绝；教材学段不匹配不能到达模板服务；同一真实大题可关联两份共享材料、四道不同题型/分值子题且按叶子题累计总分；教师选择的《赤壁赋》与模板原篇目《劝学》分离；作文要求进入 author/reviewer 输入；blind solver 只拿公开材料和题面并以叶子 ID 回报；原诗文引用为 `REVIEW`、复制原题为 `FAIL`；共享材料修订会使整组检查失效。

可复用夹具位于 `tests/fixtures/dev08-chinese-spec.json`、`tests/fixtures/dev08-template-snapshot.json` 与 `tests/fixtures/dev08-reference-text.txt`。单独复跑纵向样例：

```bash
.venv/bin/python -m unittest tests.test_dev08_generation tests.test_dev08_template_context -v
```

未验证：真实 DeepSeek Web Search 和 author/planner/solver/reviewer 调用、实际 PostgreSQL/队列/对象存储集成、浏览器角色流程与窄屏、学生 PDF/JSON 实产物及教师教学质量。所有实际计费调用与浏览器验收仍需使用独立的 DEV-08 live/E2E 报告记录。

## Astra 首轮生成边界缺陷修复复测（2026-10-01）

复测范围仅针对 Astra 初轮 `acceptance-runs/dev-08/astra/generation-boundaries-initial.json` 的五个生成断言；初轮 FAIL 原件保留。由 GPT-6-Luna-Max 执行的本地合成自检证据归档在 `acceptance-runs/dev-08/generation/generation-boundaries-fixed.json`，文件内 `executed_by` 明确记录执行者；不是独立评审结果。Astra 第二轮独立复测单独保存在 `acceptance-runs/dev-08/astra/generation-boundaries-astra-r2.json`，五项全部 PASS，`real_model_calls=false`。两材料组的小题顺序为 `[1,2,3,4]`；组内交换分值或题型时 `SHARED_MATERIAL_BINDING=FAIL`。中文回归同时确认《赤壁赋》可通过、把未选的《劝学》引入题面会失败。

命令：

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python acceptance-runs/dev-08/astra/independent_generation_checks.py ../generation/generation-boundaries-fixed.json
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_dev08_generation tests.test_dev08_generation_boundaries tests.test_blueprint_engine tests.test_topic_diversity tests.test_generation_pipeline tests.test_candidate_integrity tests.test_review_workflow tests.test_dev08_template_context -v
```

结果：Astra 合成边界检查 5/5 PASS；本轮直接调用方回归 42 tests PASS。该 42 项范围包含模板与普通蓝图考点校验、材料组逐子题 ID/顺序/题型/分值冻结、诗文篇目校验、生成/复核与确认快照边界。没有运行模型或真实搜索调用。此前报告中的 128 项是本轮修复前的基线结果，本次没有重复全量套件。

另行运行 `.venv/bin/python tools/check_code_lines.py` 未通过：唯一报告项是协作者负责的 `services/template_search/structure.py` 共 201 行；本轮生成代理改动的自有维护文件均未超过 200 行。该协作者文件未在本次修改，需由其所有者处理后再复验全库行数门禁。

本次缺陷记录：`BUG-20261001-002`（模板考点越界）、`BUG-20261001-003`（篇名规范化）、`BUG-20261001-004`（材料组子题与冻结槽位解绑）、`BUG-20261001-005`（材料组小题全卷序号跳号）。Bug 记录分别标出本地自检执行者和 Astra 独立复测证据，引用初轮 FAIL 并留存源码指纹。真实 Hermes 命题质量、PostgreSQL/队列/对象存储、浏览器和学生产物验收仍未验证，必须由后续独立验收记录。

## Solver投影、复发篇名与原创性复测（2026-10-01）

DEV-08受影响回归运行命令：

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_dev08_generation_boundaries tests.test_dev08_generation tests.test_solver_public_projection tests.test_generation_accept tests.test_dev08_template_context -v
```

结果：22项通过。该范围含 solver-entry 对共享材料根/叶子公开结构字段的严格准入、未知字段与private/rubric递归拒绝、blind group JSON-string答案按每个叶子 ID 经 `question_review.blind_check` 接收；还覆盖真实UI古诗文预设全部篇名，确保《赤壁赋》苏轼与题面《赤壁赋》精确匹配而《后赤壁赋》不会按子串误放行。原创性回归确认复制的原卷设问有问号或保留“怎样”均为 `REFERENCE_DUPLICATE FAIL`，短原诗文引用仍为 `POETRY_QUOTE REVIEW`。模板准入测试改为真实冻结模板fixture配离线TemplateService与假存储，保留当前确认校验和全部HTTP安全断言。

新增缺陷记录：`BUG-20261001-014`（solver公开投影白名单与合同不同步）及 `BUG-20261001-015`（诗文短引用启发式豁免复制设问）。`BUG-20261001-003`按Astra从真实UI预设复现的作者后缀情况重新打开并修复；修前证据为 `acceptance-runs/dev-08/astra/poem-ui-preset-initial.json`，Astra真实Chrome预设标签r3独立复测PASS见 `acceptance-runs/dev-08/astra/poem-ui-preset-astra-r3.json`。该r3文件对应candidate源码hash `242194...fdb35`；之后只把checker版本号从9升至10使旧证据失效，篇名比较逻辑未改变。Astra对新增 `BUG-20261001-015` 复测仍待执行。

没有调用外部模型。solver入口与budget-proxy由父代理在核对运行状态后重启；实际学生投影通过重启后的容器、真实Hermes模型返回和浏览器业务流程尚未由本代理验收。

## Astra r3 原创性边界修复（2026-10-01）

Astra r3 的 `originality-astra-r3.json` 保留了前三项通过和第四项失败：复制现代设问为 `REFERENCE_DUPLICATE FAIL`、高相似问题为 `REFERENCE_SIMILARITY REVIEW`、普通原诗文引用为 `POETRY_QUOTE REVIEW` 均符合预期；共享材料父节点引用“苏子愀然，正襟危坐，而问客曰：‘何为其然也？’”被全局问号规则误判为复制。

原创性扫描现在保留题目树位置：只有最外层共享材料组的父材料被标记为材料语境，子题仍按设问规则检查；带明确引号边界的材料父节点引用可包含原文问号并进入 `POETRY_QUOTE REVIEW`。现代设问的疑问词、题目要求词仍取消引用豁免；复制文本继续 FAIL，高相似仍 REVIEW。候选校验器版本在本轮规则修复中从9升至12；父代理随后仅将版本号升至13以使旧检查证据失效，规则本身没有变化。

定向验证：

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_dev08_generation_boundaries tests.test_dev08_generation -v
```

结果：8 tests PASS，覆盖 Astra r3 四种情况、去掉问号但保留“怎样”的复现、材料父节点带问号原文引用、真实预设篇名和《后赤壁赋》精确匹配。随后重跑全部相关调用方回归，52 tests PASS，命令如下：

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_dev08_generation_boundaries tests.test_dev08_generation tests.test_solver_public_projection tests.test_generation_accept tests.test_dev08_template_context tests.test_review_workflow tests.test_validators tests.test_topic_diversity -v
```

`originality-astra-r3.json` 为修前 FAIL；Astra r4 首轮覆盖的 6 项通过，证据见 `acceptance-runs/dev-08/astra/originality-astra-r4.json`（source hash `bfd3fd95a9cce276c55c38e74f0f86e957b36f7666a917827c0c6bd8fef96305`）。之后Astra新增长引文用例，并确认旧120字限制仍会误判；该失败见 `acceptance-runs/dev-08/astra/originality-long-quotation-initial.json`，不能用首轮6项PASS覆盖此失败。没有调用模型。

## Astra 长引文边界修复（2026-10-01）

根因是原创性扫描把各个prompt block拆开后丢失材料父节点语境，并对引用统一套用120字上限。现在只对最外层共享材料父prompt汇总标题上下文，篇名必须与教师允许篇目精确相等；标题块和引文可跨prompt block。带允许篇名的父材料引文不受120字限制，最终仍为 `POETRY_QUOTE REVIEW`。子题不继承父节点的引用资格；现代设问词和操作要求会阻断引用豁免；未标来源的现代共享材料复制仍 `REFERENCE_DUPLICATE FAIL`。逻辑修复时版本为12；父代理随后只将版本号改为13，不改变规则。

修后定向套件：`tests.test_dev08_generation_boundaries tests.test_dev08_generation`，8 tests PASS，包含短/长、跨prompt block、父子设问及未标来源现代材料重复。Astra r5发现两项r4短父材料引用回归；实现恢复无标题块但教师已选择篇目的短引文REVIEW，同时保留长引文需父材料精确篇名上下文的规则。Luna本地运行Astra-authored `independent_originality_checks.py` 全部9项PASS，预检证据为 `acceptance-runs/dev-08/generation/originality-luna-r5-preflight.json`，明确不是独立Astra验收。随后Astra r6独立复测9/9 PASS，source hash与当前实现一致，证据见 `acceptance-runs/dev-08/astra/originality-astra-r6.json`。未发起模型调用。
