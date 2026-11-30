# 批次 4 验收报告：受控 AI 兜底与跨学科故障回放集（2026-11-20）

## 1. 本批次交付范围

严格遵循 [2026-11-19-paper-generation-recovery.md](file:///Users/fangzengxing/zhijuan_spec_v1_4/docs/plans/2026-11-19-paper-generation-recovery.md) 的架构红线，在无工具隔离与双副本校验前提下完成批次 4（纯后端、工具与离线回放测试；**未改动 `apps/web/` 前端页面，未执行浏览器端验收**）：

1. **受控单题 `node_patch` 自愈与预算防线**：
   - 新增 [recovery_budget.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/recovery_budget.py)（`max_recovery_uncached_tokens`、`uncached_tokens_used`）：基于 DSH 用量语义扣减 `cacheReadTokens` / `cached_tokens` 后统计非缓存输入+输出 token，受 `ZHIJUAN_MAX_RECOVERY_UNCACHED_TOKENS` 上限约束。
   - 新增 [node_patch.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/node_patch.py)（`plan_node_patch`、`apply_node_patch`）：
     - 仅匹配 9 类明确单题校验错误白名单（配图缺失、选择题缺少选项、中文提示/非选择题改题型/参考题号/短语空格/作答区问题），隐私泄露或整卷结构错误直接拒收。
     - 仅向 `paper_editor` 发送包含所属 `section`、可选所属 `shared_material` 与目标子树的最小切片，不含其他兄弟题目。
     - 单任务硬限制最多 `1` 次 `node_patch`（`node_patch_used`）+ 幂等键去重（`seen_patch_keys`）。
     - `apply_node_patch` 禁止 `set_document_format` / `set_title` / `insert_section` / `move_node`、禁止删除主目标节点、禁止向目标子树外插入或修改任何节点；通过 `apply_proposal` + `node_hashes` 证明目标外节点哈希 100% 不变，并在双副本提交前重新走完 `validate_paper` / 配图 / 合同 / 题型全量校验。
   - 更新 [generation_policy.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/generation_policy.py) 与 [worker.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/worker.py)：在 `draft_generation` 触发单题白名单失败时调度 `pending_node_patch`，期间保护 `draft_author` 原始 `candidate_ref` 不被补丁响应覆盖，并在 `update()` 返回最新 `job` 快照避免版本冲突；`paper_editor` 返回 `UNKNOWN` / `TIMED_OUT` / `FAILED` / `BUDGET_EXCEEDED` / 越界篡改时**0 次重试**并立即退化至 Tier 3 `try_partial_draft`（`PARTIAL`）或 `PAUSED`。

2. **非标准 Word 模板受控 AI 槽位识别兜底（`ZHIJUAN_AI_SLOT_FALLBACK`）**：
   - 新增契约 [preview-slot-mapping-v1.schema.json](file:///Users/fangzengxing/zhijuan_spec_v1_4/contracts/preview-slot-mapping-v1.schema.json)，并在 [prompt.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/agent_runtime/dsh/prompt.py) 与 [final_payload.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/agent_runtime/validation/final_payload.py) 增加 `draft_layout_mapper` + `preview-slot-mapping-v1` 分发。
   - 新增 [ai_slot_fallback.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/ai_slot_fallback.py) 并接入 [layout.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/layout.py)、[render.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/render.py) 与 [\_\_init\_\_.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/services/draft_first/word_inplace/preview_v2/__init__.py)：
     - 环境变量 `ZHIJUAN_AI_SLOT_FALLBACK` **默认关闭**，无编号模板在默认配置下保持报错拦截，兼容现有安全门禁测试。
     - 仅向单次无工具 DSH 调用发送结构化块摘要（无原始 OOXML）；严格校验 `header_end_index`、`frame_start_index`、`question_start_indices`、`heading_indices` 的边界、区段非空、严格递增与互斥；失败/`UNKNOWN` 不重试。
     - 识别结果继续执行现有确定性 `assert_frame_safe`、`RenderClaims` 与 4D OOXML 树完整性校验，`render.py` 对少题位模板做 `slot_index` 夹紧防止越界。

3. **跨学科 10 场景离线故障回放集与专项测试**：
   - 新增 [replay_fault_fixtures.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/tools/replay_fault_fixtures.py)、[replay_fault_scenarios_b13.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/tools/replay_fault_scenarios_b13.py) 与 [replay_fault_recovery.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/tools/replay_fault_recovery.py)，零真实模型调用成本输出 [summary.json](file:///Users/fangzengxing/zhijuan_spec_v1_4/acceptance-runs/recovery-batch4-20261120/summary.json)。
   - 新增单元测试 [test_batch4_controlled_ai_and_replay.py](file:///Users/fangzengxing/zhijuan_spec_v1_4/tests/test_batch4_controlled_ai_and_replay.py)。

## 2. 自动化测试与工程门禁结果（最终修改后实测）

| 检查项 | 命令摘要 | 结果 |
| --- | --- | --- |
| 批次 4 与跨批次回归（15 模块 `unittest`） | `unittest tests.test_batch4_controlled_ai_and_replay ... tests.test_live_budget_http_diagnostics` | **103 tests OK**（0 失败，0 错误） |
| 批次 1 回归（`pytest`） | `pytest -q tests/test_batch1_* tests/test_material_title_prefill.py` | **17 passed** |
| 10 场景跨学科离线回放 | `.venv/bin/python tools/replay_fault_recovery.py --out-dir acceptance-runs/recovery-batch4-20261120` | **total=10, passed=10, failed=0, deadlocks=0, auto_replays=0, private_leaks=0, model_calls_live=0** |
| 单文件 200 行门禁 | `.venv/bin/python tools/check_code_lines.py` | **0 maintained files exceed 200 lines** |
| 项目账本结构校验 | `.venv/bin/python tools/project_memory.py check` | **PASS**（`record_structure_only`；原有 2 条 stale 提示未动） |

### 10 场景回放明细（来自 [summary.json](file:///Users/fangzengxing/zhijuan_spec_v1_4/acceptance-runs/recovery-batch4-20261120/summary.json)）

- `S01`（小学语文 / Batch1）：多文件局部隔离容错 — **PASS**
- `S02`（初中历史 / Batch1）：Word/PDF 独立交付解耦 — **PASS**
- `S03`（初中地理 / Batch1）：`RECONCILING` 只读核对解锁 — **PASS**
- `S04`（小学英语 / Batch2）：嵌套节点 4D 树与前序书签完整 — **PASS**
- `S05`（高中数学 / Batch3）：有限修复降级 `PARTIAL` — **PASS**
- `S06`（高中物理 / Batch3）：403 与余额不足诊断拆解 — **PASS**
- `S07`（初中化学 / Batch4）：受控单题 `node_patch` 自愈 — **PASS**
- `S08`（高中生物 / Batch4）：`node_patch` 越界拒收降级 `PARTIAL` — **PASS**
- `S09`（初中语文 / Batch4）：隐私红线阻断降级与补丁 — **PASS**
- `S10`（小学音乐 / Batch4）：非标准 Word AI 槽位映射兜底 — **PASS**

## 3. 本机服务重载与全 4 批次收口状态

- **数据库静态检查**：重载前查询 `zhijuan_local`，确认 `generation_jobs` 中 `QUEUED/RUNNING = 0` 且 `generation_job_outbox` 未派发 `dispatched_at IS NULL = 0`。
- **服务热重启**：使用 `launchctl kickstart -k` 重载 `com.zhijuan.local.api` 与 `com.zhijuan.local.worker`，访问 `GET http://127.0.0.1:8000/readyz` 返回 **HTTP 200**，状态 `"status":"READY"`（`database/queue/author/isolated_solver/broker/worker/dispatcher/budget` 全绿）。
- **全 4 批次收口总览**：
  - Batch 1（局部隔离、Word/PDF 解耦、`RECONCILING` 解锁与桌面端验证）：已完成（见 [recovery-batch1-20261120/report.md](file:///Users/fangzengxing/zhijuan_spec_v1_4/acceptance-runs/recovery-batch1-20261120/report.md)）。
  - Batch 2（`RenderClaims` 书签完备性与 4D OOXML 树完整性）：已完成（见 [recovery-batch2-20261120/report.md](file:///Users/fangzengxing/zhijuan_spec_v1_4/acceptance-runs/recovery-batch2-20261120/report.md)）。
  - Batch 3（有限生成修复、`candidate_ref` 外置、Tier 3 `PARTIAL` 降级与网关 403/余额诊断拆分）：已完成（见 [recovery-batch3-20261120/report.md](file:///Users/fangzengxing/zhijuan_spec_v1_4/acceptance-runs/recovery-batch3-20261120/report.md)）。
  - Batch 4（受控 `node_patch`、非标准 Word 槽位识别兜底、`ZHIJUAN_AI_SLOT_FALLBACK` 默认关闭开关及 10 场景跨学科离线回放）：已完成（本报告）。
- **未执行 / 边界说明**：本次回放与单测采用受控离线桩，未调用真实付费大模型；Batch 4 未修改前端界面，未重跑浏览器 UI 验收（桌面端 UI 验收见 Batch 1 报告）。
