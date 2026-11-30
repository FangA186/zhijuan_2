# 多卷生成 · 阶段二（生成与恢复）验收报告

- **日期**：2026-11-24
- **范围**：桌面 PC 端（1440×900，不执行窄屏/手机/平板布局测试），全链路零付费模型调用
- **环境**：
  - 数据库：本机隔离开发库 `127.0.0.1:55432 / zhijuan_local`（仅应用 `database/014_exam_batch_runs.sql` 建表）
  - 后端：`uvicorn services.api.main:app --host 127.0.0.1 --port 18000`
  - 前端：`VITE_API_BASE_URL=http://127.0.0.1:18000/v1 npm run dev -- --host 127.0.0.1 --port 5173`
  - 测试会话：`84a6e274-0fc8-570a-80dc-23a365b94d23` / 批次 `brun_9fc5028e0c434cad`

## 1. 桌面 PC 浏览器验收记录（`http://127.0.0.1:5173`）

### 初次测试发现并修复的缺陷
1. **历史分组接口 404**：`GET /v1/workbench/sessions/grouped` 被更早注册的 `/v1/workbench/sessions/{session_id}` 拦截匹配；已改为独立路径 `GET /v1/workbench/batch-history`。
2. **无参考卷子会话读取 500**：`build_derived_child_input` 为无参考卷子会话写入了空 `structure` 占位导致 `snapshot()` 触发 `KeyError: 'total_score_x100'`；已改为仅当父会话存在已解析 `structure` 时才写入 `child_state`。
3. **子会话初始省市展示补齐**：在 `child_state.material_understanding.values.region` 中将 region 字典转为省市全称字符串，避免进入子会话设置页时省市下拉为空。

### 验收结果（全部场景通过，零控制台报错，零 4xx/5xx 请求）

| 场景 | 操作步骤与观察结果 | 结论 |
| --- | --- | --- |
| 1 · 多卷出题进度页展示 | 进入「AI 出题」展示「多卷出题进度」（`阶段二四单元验收批次 · 分单元出卷`）、Token 预算（`已结算 18,000 · 在途预留 0 / 上限 150,000`）、4 行表格（第 1 行已出稿、第 2/4 行排队中、第 3 行失败含「离线模拟第3卷失败」与「重试此卷」按钮）及底部可用「取消剩余任务」按钮 | PASS |
| 2 · 取消剩余任务、刷新恢复与再开一批预算确认区 | 点击「取消剩余任务」（`POST /batch-runs/.../cancel` 返回 `200`）→ 第 2/4 行及批次状态转为「已取消」，出现「再开一批」按钮 → 整页刷新后状态完整保留 → 点击「再开一批」展示「Token 上限（默认 200000）」「本次授权」「生成 4 套试卷」确认区，点击「← 返回当前批次」返回进度页 | PASS |
| 3 · 历史按批次折叠、检索自动展开与进入子卷 | 打开「历史试卷」抽屉（`GET /v1/workbench/batch-history` 返回 `200`）→ 「阶段二四单元验收批次（4 套）」折叠展示不与子卷平铺重复 → 搜索「单元三」批次自动展开并命中「单元三 结字规律（7）练习卷」 → 点击进入独立子会话 `bchild_a87c9ca1d47a45b9`（`GET /sessions/bchild_...` 返回 `200`），标题与单卷要求「侧重阅读」正常展示，控制台零报错 | PASS |

- **宿主核验截图证据**：`acceptance-runs/2026-11-24-multi-paper-phase2/final_step_36.png`（场景 3 点击进入第 3 卷独立子会话后的桌面截图）。

## 2. 自动化测试与静态门禁

- `.venv/bin/python -m unittest -v tests/test_exam_batch_runs.py tests/test_exam_batch_manifest.py tests/test_public_errors.py`：全部通过（覆盖双标签页不同请求键去重与另开新批、模板升级/删附件后冻结读取、分单元他行要求隔离、逐次 token 预算硬封顶/重复回执幂等结算/未知回执锁留、A/B 蓝图对账零子卷派发与重试复用冻结蓝图、取消剩余任务与跨教师 403）
- `node --test tests/frontend_batch_manifest.test.mjs tests/frontend_guidance_facts.test.mjs`：5/5 通过
- `cd apps/web && npm run build`：`tsc -b && vite build` 零错误通过
- `.venv/bin/python tools/check_code_lines.py`：`0 maintained files exceed 200 lines`
