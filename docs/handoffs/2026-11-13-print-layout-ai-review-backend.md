# DEV-25 后端交接：版式 AI 逐页视觉复核与修复闭环

快照：2026-11-14 00:40 CST。仓库 `/Users/fangzengxing/zhijuan_spec_v1_4`，分支 main，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`。未提交、未推送；仓库存在大量他人/用户未提交改动，本轮只改下列文件，未回退任何既有工作。

## 结论

后端离线链路已接通：渲染 → 逐页视觉检查 → 白名单工具修复 → 重渲染 → 最终复核；自动修复最多应用 2 轮后持久 `PAUSED`，续修需显式授权并绑定内容版本与候选哈希。

- 48 项版式相关单元测试通过（`test_layout*` 全量）。
- `tools/check_code_lines.py`：0 个文件超 200 行。
- 未调用真实模型、未启动队列、未重发历史任务、未提交推送。

## 本轮修复的缺陷

| Bug | 症状 | 修复 |
| --- | --- | --- |
| BUG-20261114-001 | `_dispatch` 内闭包未正确绑定外层 `job`，一进入复核即 `UnboundLocalError`，runtime 调用数为 0 | `dispatch` 声明 `nonlocal job`，先更新 `stage/active_request/attempts` 再调用 runtime；未 mock 的测试证明真实调用 |
| BUG-20261114-002 | `persist` 丢弃 `update` 返回的新 job，`finish_layout` 的 `RUNNING + version` CAS 拒绝所有终态 | 每次 `update` 都回写 `job`；finish 使用最新版本；CAS 未放宽 |
| BUG-20261114-003 | 重建从 0 轮计数，可再自动修复两轮；`rebuild` 默认 `authorize_model=false` 仍调用视觉模型 | 新增 `rebuild_binding` 继承 `applied_repair_rounds/repair_limit`；未授权重建置 `skip_visual_review`，仅重渲染后 `PAUSED`；续修入口清除该标记 |

同时修正：`tool_audit` 只接受带 `workspace_confined=true` 的单个结构化对象（不再把 dict 展开成 key 字符串），`review_audit` 随 `visual_review` 一同持久化与返回。

## 修改文件

- `services/draft_first/layout_review_loop.py`（新文件，102 行）：复核/修复状态机、`_dispatch`、2 轮上限与持久暂停。
- `services/draft_first/layout_visual_review.py`（新文件，79 行）：分批覆盖校验、PASS/REVIEW/FAILED/UNKNOWN 归并、工具审计校验。
- `services/draft_first/layout_review_state.py`（新文件，48 行）：状态投影构造与 usage 合并。
- `services/draft_first/repository_layout_continue.py`：显式续修复制任务，绑定哈希/版本，继承轮次预算。
- `services/draft_first/repository_layout.py`（149 行）：重建继承预算、未授权置 `skip_visual_review`、语义映射失败时明确拒绝。
- `services/draft_first/layout_continuation.py`（43 行）：`rebuild_binding` 纯函数门。
- `services/draft_first/layout_worker.py`（75 行）：渲染后按 `skip_visual_review` 走无模型分支，直接 `PAUSED` 待确认。
- `tests/test_layout_visual_chain.py`（137 行）：未 mock dispatch、真实版本 CAS、无模型重建。
- `tests/test_layout_rebuild_gate.py`：重建预算纯函数测试。
- `progress/bugs/BUG-20261114-001/002/003.yaml`：缺陷记录（Notion 待负责人同步）。

## 接口契约（给前端/Gemini）

`visual_review` 对象（`contracts/layout-review-state-v1.schema.json`，`additionalProperties=false`）：

```ts
type VisualReviewStatus = 'PENDING' | 'RUNNING' | 'REVIEW' | 'PASS'
  | 'PAUSED' | 'BLOCKED' | 'UNKNOWN';
interface VisualReview {
  status: VisualReviewStatus;
  applied_repair_rounds: number;      // 0..50，已真正应用的修复轮次
  issues: { page: number; message: string; source: 'AI' | 'MECHANICAL' }[]; // 最多 80
  candidate_sha256: string | null;    // 64 位小写十六进制，未渲染时为 null
  content_revision: number;           // >=1
  usage: { prompt_tokens: number; completion_tokens: number;
           total_tokens: number; runs: number };
  can_continue: boolean;
  blocked_reason: string | null;      // <=600 字
}
```

- 查询：`GET /v1/workbench/sessions/{sid}/layout-jobs/{job_id}`，响应 `visual_review` 可为 `null`（旧任务），前端需判空。
- 续修：`POST /v1/workbench/sessions/{sid}/layout-jobs/{job_id}/continue-review`，body `{target_version, content_revision, candidate_sha256, authorize_model: true}`，沿用 `Idempotency-Key` 头；未显式 `true` 返回 422。
- 重建：`POST .../layout-jobs/{job_id}/rebuild`，body `{target_version, allow_content_rebind?: bool, authorize_model?: bool}`；未授权时不调用模型，结果 `PAUSED` 等待确认。
- 采用：`POST .../layout-jobs/{job_id}/adopt` 仍要求机械检查 `PASS` 且 `visual_review.status == 'PASS'`，且重算绑定一致。
- 权限：以上路由全部挂在 `dependencies=[Depends(local_teacher)]`，仅本机教师工作台可访问；`visual_review` 不出现在学生投影。

## 关键语义

- 自动修复上限为 2 个“已应用”轮次；达到后 `PAUSED`、`can_continue=true`，说明继续会消耗 tokens。
- `UNKNOWN` 结果只 `RECONCILING`，不自动重发。
- AI `PASS` 不能覆盖机械 `FAIL`；机械检查未通过时终态 `FAILED`。
- 续修必须同时匹配内容版本、候选 Word 哈希、任务版本与幂等键；刷新/换格式/同内容重建都不会重置轮次。
- 无模型重建：沿用旧映射重渲染，`visual_review` 记 `PAUSED` 且沿用已用轮次，零模型调用。

## 验证命令与真实结果

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_layout*.py'
# Ran 48 tests ... OK
.venv/bin/python tools/check_code_lines.py
# 0 maintained files exceed 200 lines
.venv/bin/python tools/bug_memory.py check
# 见下：通过（依赖本文件存在）
```

测试先保留失败证据再修复：`test_full_chain_finishes_with_the_current_job_version` 曾失败（版本断言与真实递增不符），修正后通过；`test_unauthorized_rebuild_...` 首跑因缺少 repository/store stub 报错，补齐后通过。

## 失败尝试与未完成

- 未跑真实 Postgres 集成：本环境无测试库，`admit_layout/continue_layout_review` 的 DB 事务路径只经纯函数与 worker stub 覆盖，需在测试库补一次端到端（创建/重建/续修/采用）。
- 未调用真实视觉模型（授权边界），故 dsh 侧 `layout_visual_reviewer` 的真实工具审计仍只由契约测试覆盖。
- 前端构建与 520px 弹窗接入属 Gemini；本轮未触碰 `apps/web`。
- Notion 未同步（本会话无 Notion 工具），Bug 卡与总览由 ChatGPT 统一更新。
- `BUG-20261113-006`（PDF 垂直符号提取顺序 FAIL）仍 OPEN，AI PASS 不得覆盖。
