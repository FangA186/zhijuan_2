# DEV-25 先初稿后评分、点选编辑与客户定稿 — 实施证据报告

日期：2026-10-30（Asia/Shanghai）。本报告登记已执行且可复现的离线、隔离库与真实模型证据；实际浏览器和逐页文件验收未执行，标记 NOT_RUN，不得据此宣称产品完成或 APP-E2E 通过。真实模型小卷已获用户授权并产生真实 DeepSeek 调用与用量。

## 实际代码版本与现场

- Git HEAD：`5dca92dbc0623998aae37f8bffeb4d013e104879`；分支 main；接手时已有大量未提交/未跟踪改动，全部保留，未重置、未统一格式化、未提交。
- 新增未跟踪文件：`services/draft_first/`、`skills/{draft-author,paper-editor,scoring-planner,paper-reviewer,answer-author}/SKILL.md`、`contracts/draft-spec-v1.schema.json`、`contracts/paper-content-v1.schema.json`、`contracts/scoring-plan-v1.schema.json`、`contracts/draft-generation-v1.schema.json`、`contracts/paper-operation-v1.schema.json`、`contracts/paper-review-v1.schema.json`、`contracts/teacher-answers-v1.schema.json`、`database/010_draft_first.sql`、`docs/decisions/2026-10-30-draft-first-workflow.md`、前端新组件与 `apps/web/src/types/draftPaper.ts`、`apps/web/src/lib/apiDraftPaper.ts`、`apps/web/src/pages/conversation/useDraftPaper.ts` 等。
- 修改：`services/api/main.py`、`services/worker/workbench_dispatch.py`、`services/workbench/snapshot.py`、`services/agent_runtime/{skills.py,contract.py,dsh/prompt.py,validation/final_payload.py,validation/budget_receipt.py}`、`services/hermes_adapter/{adapter.py,runtime_factory.py,run_request.py}`、`tools/deepseek_json_contract.py`、`services/requirements/validation.py`、`services/workbench/template_binding.py`、`services/exam/template_structure.py`、`services/workbench/workflow_sections.py`、`apps/web/src/{lib/api.ts,types/conversation.ts,pages/conversation/GuidanceFields.tsx,pages/conversation/WorkbenchFlow.tsx,pages/conversation/WorkbenchProgress.tsx}`，以及账本 `progress/{extra-tasks.yaml,work.yaml,features.yaml}`、Bug 记录 `progress/bugs/BUG-20261030-005.yaml`。

## 逐项证据矩阵

| ID | 主题 | 结果 | 证据 |
| --- | --- | --- | --- |
| D01 | 无总分初稿生成不伪造分数 | PASS（真实模型 + 渲染） | 真实 draft_author 产出 5 题 EDITABLE_DRAFT（无分值）；`test_draft_render` 无“0分” |
| D02 | 独立评分项 26+30+42+2 | PASS（旧模式修复 + 真实模型） | 旧模式 4/4；真实评分方案保留独立2分并闭合 100 |
| D03 | 无分值练习卷不显示 0/null | 部分 | 渲染不印分；客户确认逻辑实现，浏览器未验=NOT_RUN |
| D05 | 评分关系与差异 | PASS（真实模型） | 首轮诚实标记两道现代文拆分 UNRESOLVED，细化后闭合 maximum=10000、unknown=[] |
| D06 | 多教材隔离与来源 | 沿用 | 复用现有多教材链路，未新增回归；真实未验=NOT_RUN |
| E01-E06 | 点选/CAS/撤销/迟到 | PASS（纯领域 + DB CAS） | `tests/test_draft_content.py` 8 项；`tests/integration/test_draft_first_postgres.py` 覆盖应用/撤销/不可变历史/过期提案冲突 |
| A01 | 学生/教师隔离 | PASS（结构 + 真实投影） | 私有标记拒绝；真实 draft_author 输出经 normalize+validate 仅保留公开 PaperContentRevision 字段 |
| A02 | 同 revision 套件 | 部分 | 渲染按 content+scoring+confirmation 绑定；真实字节下载未验=NOT_RUN |
| A03 | 修改后失效 | PASS | `apply_proposal` 返回 stale_artifacts；`tests/integration/test_draft_first_postgres.py` 验证内容修改后 artifact 置 STALE、确认 SUPERSEDED |
| R01 | 标准初稿路径 | PASS（离线） | `render_student` 明确标“初稿/待客户确认”与“未完整”，不复用旧分值门禁 |
| R02 | UNKNOWN 不重发 | 实现 | worker/artifact_worker 对 UNKNOWN/TIMED_OUT 转 RECONCILING，不自动重发；真实未验=NOT_RUN |

## 已执行命令与结果

- `ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL= .venv/bin/python -m unittest tests.test_draft_content tests.test_draft_scoring tests.test_independent_scoring_legacy tests.test_draft_worker tests.test_draft_render` → 31 tests OK。
- 隔离 PostgreSQL（一次性 docker postgres:18，端口55439，结束后已删除）按序应用 `database/001..010` 迁移成功；`tests/integration/test_draft_first_postgres.py` 3 项通过（生成/应用/撤销/不可变历史/过期冲突、评分/确认/artifact READY→STALE、GET /paper HTTP 路由）。
- `npm run build --prefix apps/web` → 构建通过（tsc + vite，1840 模块）。
- `node --test tests/frontend_draft_guidance.test.mjs tests/frontend_draft_panels.test.mjs` → 5 tests OK（无总分字段、启用入口、四字段提交、提问/修改/评分/应用提案、客户定稿）。
- `services.api.main` 导入 OK（27 路由）；`services.draft_first` 各模块导入 OK。
- `tools/check_code_lines.py` → 0 个自有文件超过 200 行。
- `tools/project_memory.py check` → PASS（record_structure_only；FEAT-DEV-STRUCTURE/MEMORY 为既有 STALE 提示）。
- 旧模式回归：`test_requirements_validation` 等 33 项中 31 项通过；2 个 ERROR 为既有测试 session 缺 `state` 的 KeyError（`requirements/confirmation.py`、`guidance_submission.py` 链路未在本任务修改，接手前即存在）。

## 真实模型小卷（用户授权计费）

`acceptance-runs/draft-first-20261030/live-smoke.py` 通过 `services.draft_first.runtime.DraftRuntime`（engine=deepseek_harness，model=deepseek-flash，官方 DeepSeek 接口）执行真实两本教材小卷（七年级语文上/下册，3 个已选目录，原卷评分事实 26+30+42+独立书写2=100，控制约5题）：

- `draft_author` 一轮成功：EDITABLE_DRAFT、43 节点、5 道题；公开输出经 `normalize_paper`（仅保留 PaperContentRevision 顶层字段）+ `validate_paper`（schema/层级/私标记）通过，不含分值、答案或私有字段。
- `scoring_planner` 首轮成功：生成结构化评分方案，独立书写2分、三个大题小计 26/30/42；两道现代文题因“30分”不足以确定单题拆分被诚实标 UNRESOLVED，未知值未当作0。
- `scoring_planner` 细化一轮成功：按指令“30分均分给两道现代文题”将 q-2/q-3 设为各15分；结合确定性“单子项小计闭合”规则，最终 `maximum_x100=10000`、`regular_x100=10000`、`unknown_item_ids=[]`（见 `live-closure.json`）。
- 用量与产物：证据写入 `live-evidence.json`（脱敏：角色、状态、节点/题数、usage、事件）、`live-paper.json`（公开题面）、`live-plan.json`（评分方案，教师侧），不含密钥、私有推理或参考答案。

过程中发现并修复三处生产问题：①评分角色原先经 `paper-operation-v1` 包装导致严格 schema 不约束评分结构，已改为 `scoring-plan-v1` 直出并同步 prompt/final_payload/deepseek_json_contract；②draft_author 的 `paper` 泛对象会带出模型元数据，已加 `normalize_paper` 仅保留公开字段；③单根 section 假设不符合多题卷结构，已放宽为多个顶层 section，并对“已知小计且单一子项”做确定性闭合。

## 未执行与待独立验收

1. 隔离 PostgreSQL 迁移 010 已在一次性容器验证（应用成功 + 3 项集成测试通过），生产环境 DDL 未执行。
2. 真实模型小卷已按用户授权执行（draft_author 1 次、scoring_planner 2 次）；生产 DDL、发布未执行。
3. 未在真实浏览器验证桌面与 390px、按钮禁用原因、网络响应、刷新恢复和控制台。
4. 未做真实 Word/PDF 逐页视觉核对；仅离线合成样本 DOCX/PDF 转换。
5. 未重发或改动 95d6 会话的旧 PAUSED 任务及其审计。
6. `BUG-20261030-005` 的 Notion 同步未执行（本会话无 Notion MCP），保留待同步。

## 未解决问题

- DraftSpec 的 curriculum_selection/content_outline 字段仍是宽对象，需服务层在真实目录下校验结构。
- 前端点选编辑的图片修改、共享材料依赖复核等为提案+服务端重算骨架，真实交互待浏览器验收。
- 初稿 PDF 的 render_manifest 页面区域映射仍为 null（POC 未做 DOCX→PDF 定位验证）。
