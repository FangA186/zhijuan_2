# DEV-11 语义 v2 移交：进度快照与 Codex 接手指引

交接日期：2026-10-20。产出方：ZCode 工作流会话；用户已停止工作流，改由 Codex 接手。
必读前序文档（本文件只记录其后的增量，不重复背景）：

- `docs/plans/2026-10-20-dev11-semantic-v2-handoff.md` —— 主交接：目标、授权、红线、全部 ID 与环境。
- 根 `AGENTS.md` —— 工作约束。
- 本文所有 ID/状态是停止时快照，接手以实时查询为准。

## 1 进度总览：约 55%

按「v2 链路跑到 90% 视觉验收通过并完成记账闭环」的目标加权估算：

| # | 阶段 | 权重 | 完成度 | 加权 |
| --- | --- | ---: | ---: | ---: |
| 1 | v1 学生卷真实生成（12 单元/26 小问/3 页 A3 双栏/6 图），预览与 Word 下载实测（Astra 视觉 FAIL） | 15% | 100% | 15% |
| 2 | 语义绑定 v2 全套代码（schema/编译/角色/容量/编号/重绑 API+UI）+ 离线回归 47+54+21 项 | 25% | 100% | 25% |
| 3 | 预算容器 strict schema 修复（本会话完成，确定性验证通过） | 10% | 100% | 10% |
| 4 | 负向准入证据机制 + 解除重绑闸门（本会话写到一半） | 10% | ~60% | 6% |
| 5 | 真实语义重绑一次 + 严格契约采纳 | 15% | 0% | 0 |
| 6 | v2 采纳独立校验（材料顺序/复合标题/表格角色/编号/原子闭包/无泄漏） | 5% | 0% | 0 |
| 7 | 按正常链路重新生成学生卷 | 10% | 0% | 0 |
| 8 | 渲染逐页客观核查 + 浏览器实测 + 正式视觉验收 | 10% | 0% | 0 |
| 9 | 记账闭环（BUG/Notion/handoff/账本/current/finish） | 5% | ~10% | 0.5% |
| | **合计** | | | **≈55%** |

本会话三轮工作流全程**零计费调用、零模型输出**（三次均在门禁/闸门处被拦下），无新增 UNKNOWN、无新费用记录。

## 2 本会话已完成项（证据齐全）

### 2.1 预算容器 strict schema 修复 ✅

- 代码：`tools/deepseek_json_contract.py:74-78` 给生产入口 `output_schema("template_semantic_rebind")` 分支加平铺回退导入（净增 4 行，照抄同文件 :86-89 template_parser 先例；宿主机行为不变）。
- 容器：用 `.runtime/gpt-all-models/docker_control.py` 的 `replace()` 重建预算容器，helper `tools/semantic_selector_contract.py` 只读挂载为 `/app/semantic_selector_contract.py`；contracts/ledger/raw-api 挂载、env、`budget` 网络别名全部保留。
- 验证（截至停止时仍有效）：`docker exec -w /app zhijuan-workflow-20260922-live-budget-proxy-1 python -c 'from live_budget_responses import output_schema; print(bool(output_schema("template_semantic_rebind")))'` 输出 `True`；修复前同命令复现 `ModuleNotFoundError: No module named 'tools'`。

### 2.2 job 6dead88a 对账证据链 ✅

`acceptance-runs/dev11-semantic-v2-takeover-20261020/reconcile/`：budget-ledger-query.txt（账本无该任务回执、RESERVED=0）、budget-receipt-404.txt、native-run-state.txt、reconcile-path-result.json、projection-check.txt 等。结论：正常对账路径本身没问题，卡在缺"预留前拒绝"的负向准入回执。

### 2.3 重绑死锁根因定位 ✅（关键新事实）

旧任务 `6dead88a` RECONCILING 形成死锁，四点链条（证据：`acceptance-runs/dev11-semantic-layout-20261020/attempt3-blocked-report.json`）：

1. parser run `run_0f395f6d63d24bbfb3a30adab09ea8a5` status=failed，error=`HTTP 503: strict_schema_unavailable`，usage=null；
2. 503 发生在 `tools/live_budget_proxy.py` `prepare()`（预留创建之前），预算代理 `GET /internal/receipts?task_ref=workbench-structure-6dead88a-...` 返回 `receipt_not_found`——该 task_ref 永远不会有正向回执；
3. `services/hermes_adapter/budget_receipt.py` 因缺任务绑定回执把 parser FAILED 折叠为 UNKNOWN，正常对账端点第 75 次执行仍 RECONCILING；
4. `reconcile_auto_poll=false` 且 cancel 对 RECONCILING 无效，等待无法改变状态；`semantic_rebind.py:62` 准入闸因旧任务非终态拒绝新重绑，页面按钮禁用。

## 3 半成品：负向准入证据机制（接手第一件事）

主交接第 6 节要求"缺负向准入回执时保留未知状态并补齐证据机制"。机制代码已写到约 60%，**未经任何验证**：

已写（均未跟踪/未提交，混有用户原有未提交改动，**不可整文件回退**）：

- `tools/live_budget_evidence.py`（199 行，新文件）：`record_negative_admission`(:46)、`admission_context`(:67)。
- `tools/live_budget_proxy.py`：`_record_rejection` 方法及约 10 处拒绝路径接线（401 等）。注意：该文件相对 HEAD 的 diff（+82/−139）大部分是用户原有的 deepseek→gpt 网关重构，agent 增量只有负向准入部分。
- `services/hermes_adapter/budget_receipt.py`：合法终态集合含 `NOT_DISPATCHED`(:15)，新增 `_fold_never_dispatched`(:71) 及调用点(:112)。该文件为未跟踪新文件（用户 v2 工作+agent 增量）。

未做：

1. 离线单测三用例：有权威证明→FAILED、无证明→保持 UNKNOWN、存在正向回执→不折叠。
2. 独立评审：折叠是否存在任何可伪造终态的路径；`NOT_DISPATCHED` 记录能否被外部伪造/重放；无关 UNKNOWN 任务行为是否完全不变。
3. 决策记录（`docs/decisions/` 新文件）：动机、折叠边界、为何不可能伪造终态、迁移/回归与批准依据。
4. 容器重建部署：当前容器（原容器名，Up 3h）是修复 strict schema 时的版本，**不含**上述负向准入新代码；host 端改动需经同一 `replace()` 机制重建才生效。
5. **历史任务可得性验证（最关键）**：`6dead88a` 的拒绝发生在机制存在之前，代理没有该 task_ref 的 `NOT_DISPATCHED` 记录。`_fold_never_dispatched` 能否凭"receipt_not_found + parser failed(503 prepare) + usage=null"的证据链安全落 FAILED，必须先审查其证据要求；若代理无法权威证明"从未派发"，该任务只能保留未知状态并交负责人按决策流程处置，**绝不伪造**。

建议顺序：`git diff` 审查三文件 → 补测试 → 独立评审 → 决策记录 → 重建容器 → 用正常对账路径试 `6dead88a` → 确认 `semantic_rebind.py:62` 闸门解除。

## 4 未开始项（接主交接第 8 节 3-8 步）

1. 真实语义重绑一次：优先真实页面按钮「校正材料与表格绑定」，否则页面同款 `POST /v1/workbench/sessions/{id}/semantic-rebind`（If-Match=当前结构版本 ETag、全新 Idempotency-Key）；1800 秒截止；UNKNOWN/RECONCILING 即停；不得复用/重发旧 run。
2. 采纳校验：mg1 材料(p42–43)先于 q11、mg2 材料(p57–107)先于 q16、q16 真题干 p109 在位；q13/q17/q20 复合标题投影到第一个子题；表格 header/row_label/rating/response_blank 角色；主/子编号；原子闭包；教师图 p145/rId18、p157/rId19 与答案不入学生公开输入。
3. 重新生成学生卷：正常失效/确认/规划/生成链路，保留旧样卷；范围沿用展示暂定配置（三年级上册 1–4 单元、100 分、90 分钟）。
4. 渲染逐页客观核查（6 图 q9 rId12–15/q12 rId16/q16 rId17；材料顺序；题号；表格；答案泄漏）+ 浏览器实测（按钮/预览/下载/刷新）+ 正式视觉验收（达标才可声明 90%）。
5. 记账闭环：更新 `progress/bugs/BUG-20261020-002.yaml`、Notion 卡回读（https://app.notion.com/p/3fea7a41f60a812f9b61e0c5df0a8e68 ）、影响记录、独立 handoff、账本变更后 `status --write` 生成 current.md、`project_memory.py finish --task DEV-11`。

## 5 关键事实速查

- 修复验证命令：见 §2.1，当前输出 `SCHEMA True`。
- 死锁链条：见 §2.3。
- 会话 `90d500d0-2e7a-54d9-b98a-9e1150918887`；旧任务 job `6dead88a-93fb-4a0e-a452-0250d996c0f3` / run `run_0f395f6d63d24bbfb3a30adab09ea8a5`；第一次拒绝任务 job `b4cbf898-84b6-4773-9f68-c7fe1861fc5f`（模型误用生成目标 ID，提案存 `attempt1-rejected-proposal.json`）；v1 样卷 job `a25e7f32-d3d9-40c8-9083-a9ebee2ea449`。
- 容器 `zhijuan-workflow-20260922-live-budget-proxy-1`；预算账本 `/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite`（只读）。
- 模型链：parser `:8645/v1/runs` → budget-proxy `:8650/v1/responses` → `https://drc.totokens.cc/responses`；应用模型 gpt-5.6-sol/xhigh。
- 本会话新增证据目录：`acceptance-runs/dev11-semantic-v2-takeover-20261020/`（diagnosis.md、reconcile/）。

## 6 红线与授权（继承主交接，仍然有效）

- 计费调用授权有效（GPT 不限费用、继续修复）；UNKNOWN/RECONCILING 必须对账，不得盲重发旧 run、不得清除费用记录或伪造零费用。
- 禁止：SQL 直改任务终态、伪造回执、批量 reviewed=true、手工复制题目替代 Hermes、旁路 Hermes、答案/盲解链路调用。
- 不提交/推送、不 reset/clean 用户未提交修改、不动无关项目与 launchd 服务（API/Worker/scheduler 为 `com.zhijuan.local.*`）；容器仅限预算代理单个服务、保留既有挂载。
- 只做学生卷；工作区大量未提交文件，修改前核对 Git 状态。
