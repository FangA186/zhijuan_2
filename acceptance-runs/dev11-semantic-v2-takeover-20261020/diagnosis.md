# DEV-11 语义 v2 接手前只读勘察（2026-10-20）

勘察人：现状勘察员（只读子代理）。所有结论仅记录本会话实际执行的检查；未实施任何修复，未修改任何仓库文件（除本记录）与服务状态。交接背景：`docs/plans/2026-10-20-dev11-semantic-v2-handoff.md`、根 `AGENTS.md`。

## 1. 结论摘要

- 阻塞未变且已当场复现：预算代理容器导入 `tools.semantic_selector_contract` 失败，`output_schema("template_semantic_rebind")` 抛 `ModuleNotFoundError: No module named 'tools'`（容器 `/app/deepseek_json_contract.py:74`）。
- 会话任务投影仍为 QUEUED，任务仓库实际为 RECONCILING，不一致持续存在；机制线索已定位到代码：template_parse 类任务在 structure_worker 进入 RECONCILING 时不回写会话 task 投影，会话投影只在入队时写一次 QUEUED（`services/workbench/repository.py:133`）。
- 语义 v2 链路文件全部未提交：12 项中仅 `tools/deepseek_json_contract.py` 为已跟踪修改（M），其余 11 项均为未跟踪（??）。
- 修复方案定为「最小两步」：代码加平铺导入回退 + 用既有 `docker_control.replace` 机制给容器追加单文件 ro 挂载；容器 ReadonlyRootfs 排除了容器内打包。另发现 `replace()` 默认改名后缀与遗留容器名冲突，实施时必须换后缀。
- 环境健康：docker 29.5.3、API 8000 `/healthz` HTTP 200 HEALTHY、前端 3002 HTTP 200 均正常，不构成阻断；唯一 envBlocker 是预算代理 strict schema 导入失败。

## 2. 容器现状（任务 1）

### 2.1 交接命令原样复现（输出与报错原样记录）

命令：

```bash
docker exec -w /app zhijuan-workflow-20260922-live-budget-proxy-1 \
  python -c 'from live_budget_responses import output_schema; print(bool(output_schema("template_semantic_rebind")))'
```

输出（EXIT_CODE=1）：

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/app/deepseek_json_contract.py", line 74, in output_schema
    from tools.semantic_selector_contract import preserve_patterns
ModuleNotFoundError: No module named 'tools'
```

与交接文档 §6 描述一致（`docs/plans/2026-10-20-dev11-semantic-v2-handoff.md:102`）。

### 2.2 helper 单独导入验证

- 容器内 `docker exec -w /app ... python -c 'from tools.semantic_selector_contract import preserve_patterns; ...'` → `ModuleNotFoundError: No module named 'tools'`（EXIT_CODE=1）。
- 宿主机仓库根 `python3 -c 'from tools.semantic_selector_contract import preserve_patterns; ...'` → `HOST_IMPORT_OK <function preserve_patterns at 0x109f33270>`（EXIT_CODE=0）。宿主机可导入，仅容器不可。

### 2.3 容器内结构证据

- `ls /app`：全部为平铺 `.py` 模块 + `contracts/` 目录；`ls /app/tools` → `No such file or directory`；`ls /app/services` → `No such file or directory`。
- `contracts` 已挂载且包含新 schema：`/app/contracts` 内可见 `native-semantic-rebind-v1.schema.json`（另有 candidate、student-candidate、blueprint-design、question-review、template-structure 等）。
- 容器 `docker inspect`：`Image=sha256:2f17fc04...`，`Cmd=["python","/app/live_budget_proxy.py","--ledger","/ledger/acceptance.sqlite","--bind","0.0.0.0","--port","8650"]`，`ReadonlyRootfs: true`、`CapDrop: ["ALL"]`、`no-new-privileges`；18 个 `tools/*.py` 单文件 ro 绑定挂载到 `/app/<同名>.py`，`contracts` 整目录 ro 挂载，`.runtime/raw-api` 与 `/tmp/zhijuan-workflow-20260922/budget` 挂到 `/ledger`。容器无 compose 标签（`Config.Labels={}`），由脚本直启；当前 Up 约 1 小时（近期仅重启，未重建）。

### 2.4 503 的产生位置（代码定位）

- `tools/deepseek_json_contract.py:74`：`from tools.semantic_selector_contract import preserve_patterns`，无平铺回退；同文件 `:86-89` 对 `template_parser` 角色已有 `try package import / except ImportError: flat import` 先例。
- `tools/live_budget_responses.py:9-11`：优先 `from tools.deepseek_json_contract import output_schema`，ImportError 时回退平铺导入（平铺层可用），`:93` 组装 strict schema 时调用 `output_schema(role)`。
- `tools/live_budget_proxy.py:52-56`：`prepare_request(body)` 抛出的任意异常被 `except Exception` 捕获，返回 `503, b'{"error":"strict_schema_unavailable"}'`（`tools/live_budget_status.py:46` 同样）。即导入失败 → 请求准入失败 → 503，正是第二次任务报的错。

## 3. 任务状态与投影不一致（任务 2，全程 `SET TRANSACTION READ ONLY`）

查询方式：`.venv/bin/python` + psycopg 连 `.env` 的 `DATABASE_URL`（未输出凭据）。

### 3.1 任务仓库实际状态（`generation_jobs`，表列为 `exam_id, snapshot`）

job `6dead88a-93fb-4a0e-a452-0250d996c0f3`（按 `snapshot->>'job_id'` 匹配，exam_id=`template-parse:6dead88a-...`）：

| 字段 | 值 |
| --- | --- |
| status / stage | `RECONCILING` / `reconciling` |
| error | `解析运行状态仍待对账；不会自动重发` |
| error_code | `HERMES_UPSTREAM_RESULT_UNKNOWN` |
| job_kind | `template_parse`；`semantic_rebind=true`；`output_mode=structure_only` |
| hermes_run_id / run_ids | `run_0f395f6d63d24bbfb3a30adab09ea8a5` |
| usage_status / usage | `unknown` / `{}` |
| reconcile_attempts | 72 |
| last_reconciled_at | 2026-10-20T03:34:47.49Z |
| deadline_utc / reconcile_deadline_utc | 03:29:30Z / 03:34:30Z（均已过） |
| next_reconcile_at | null（已停摆，无下一次自动对账） |
| created_at / updated_at | 02:59:30.20Z / 03:34:47.51Z |
| workbench_session_id / workbench_target_version | `90d500d0-...` / 35 |
| semantic_frozen | mode=native，template c5d1c6e7-...，source_sha256 d3e3244f...，structure_version 3 |

状态与交接文档 §6 一致（QUEUED↔RECONCILING 不一致持续存在，job 停在 RECONCILING）。

### 3.2 会话任务投影（`workbench_sessions.session_id=90d500d0-...`，version=36，updated_at=02:59:30.208416Z）

- `snapshot->'workflow'`：keys=`authorized_spec_revision, confirmed_template, draft, file_job_id, generation_job_id, generation_mode, missing_fields, plan_id, render_fit_report, requires_teacher_review, review_item_count, spec_revision, stage, summary, updated_by`。全文不含 job 6dead88a；`file_job_id`/`generation_job_id` 均为旧成功 job `a25e7f32-d3d9-40c8-9083-a9ebee2ea449`；`workflow.stage='completed'`，summary 为学生卷已生成文案。
- **QUEUED 的实际位置**：`snapshot.task` = `{"id":"6dead88a-93fb-4a0e-a452-0250d996c0f3","stage":"queued","status":"QUEUED","progress":0}`。

### 3.3 不一致的原因线索（代码证据）

- 入队时一次性写投影：`services/workbench/repository.py:128-138` 在插入 `generation_jobs` 的同一事务里把会话 `task` 写成 `{id, status:"QUEUED", stage, progress:0}`（`:133`）。会话 updated_at（02:59:30.208）与 job created_at（02:59:30.202）同秒，说明此后投影再未写过。
- RECONCILING 转移不回写：`services/workbench/structure_worker.py:161-167`——任务执行异常且 `uncertain`（有 hermes_run_id、状态 RUNNING、hermes_output_valid 为 None）时置 job 为 RECONCILING，只更新 `generation_jobs`，不写会话 task；对照 workflow 驱动只对 planning/generation 任务回写 RECONCILING（`services/workbench/generation_reconcile.py:50,83,90` 附近）。
- 终态才回写：`services/workbench/command_worker.py:42,59`（`_finish`/`_reconciling_diagnostic` → `repository.py:141-166` 的 `save_command_output` 才重写会话 `task`）。第二次任务因 503 未产生终态（native failed、无回执、HERMES_UPSTREAM_RESULT_UNKNOWN），因此会话投影停在入队时的 QUEUED。
- 时间线归纳：QUEUED（入队 02:59:30）→ 调度 → 预算准入 503 strict_schema_unavailable → structure_worker 置 RECONCILING（03:34 前后多次对账共 72 次，均因 strict schema 仍不可用无进展）→ 对账截止已过、next_reconcile_at=null → job 停摆 RECONCILING，会话投影从未同步。

### 3.4 预算账本核对（只读 SQLite：`/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite?mode=ro`）

- 表：`budget(name, calls, reserved_cny)`、`reservations(id, name, created_at, updated_at, status, reserved_cny, http_status, ..., role, task_ref, request_image_count)`。
- 全表按 job id `6dead88a-...` 与 run id `run_0f395f6d...` 的所有列 LIKE 搜索：**0 行命中**（无该任务绑定回执）。
- 最近一条 `template_semantic_rebind` 回执是第一次任务的：id=1024，created 2026-10-20T02:42:09Z，status=SUCCEEDED，task_ref=`workbench-structure-b4cbf898-84b6-4773-9f68-c7fe1861fc5f`，http_status=200，reserved_cny=1。
- `budget` 行：`('zhijuan-workflow-20260922', 1024, 1024)`；reservations 状态分布 SUCCEEDED=1005、UNKNOWN=16、TRUNCATED_OUTPUT=2、NOT_DISPATCHED=1。
- 结论：第二次任务确实没有预算回执/费用记录（RESERVED 为 0 与账本一致），但这不等于零费用终态——严格 schema 准入失败发生在预订之前，属"未发生计费调用"证据，对账时按此口径处理，不得伪造。

## 4. 语义 v2 链路 Git 状态（任务 3）

`git status --porcelain`（指定路径，2026-10-20 本会话执行）：

```text
 M tools/deepseek_json_contract.py
?? contracts/native-semantic-rebind-v1.schema.json
?? services/reference_layout/native_numbering_roles.py
?? services/reference_layout/native_render.py
?? services/reference_layout/native_semantics.py
?? services/reference_layout/native_semantics_diagnostics.py
?? services/reference_layout/native_semantics_projection.py
?? services/reference_layout/native_semantics_public.py
?? services/workbench/native_semantic_compiler.py
?? services/workbench/native_semantic_guard.py
?? services/workbench/semantic_rebind.py
?? services/workbench/semantic_rebind_runtime.py
?? skills/template-semantic-rebind/
?? tools/semantic_selector_contract.py
```

要点：全部 v2 新代码未跟踪、契约 schema 未跟踪；仅 `tools/deepseek_json_contract.py` 是已跟踪文件的修改。与交接文档"工作区有大量原有未提交及未跟踪文件"一致，工作分支 main（commit 5dca92db）。按约束未做任何 add/commit/push。

## 5. 修复方案（任务 4，只方案不实施）

### 5.1 容器定义现状（依据）

- 该容器非 compose 管理（`Config.Labels={}`），由 `.runtime/gpt-all-models/deploy.py` 一类脚本经 Docker API 直建直改。
- 重建机制：`.runtime/gpt-all-models/docker_control.py:36-64` `replace(name, env_updates, extra_binds=(), remove_env=(), *, image=None, suffix=...)`——备份旧容器 JSON 到同目录（已存在则不覆盖）、把 `extra_binds` 追加到既有 `HostConfig.Binds`（同目标路径替换）、stop→rename→create→start，**完整保留现有 binds/env/网络别名 `budget-proxy`**。`deploy.py:51-55` 展示过给该容器追加挂载的成熟用法。
- 容器 `ReadonlyRootfs: true` + `CapDrop ALL`：**容器内 `docker cp` 打包/写文件不可行且重启即失**，排除"容器内打包"路线。

### 5.2 推荐最小方案（两步，均为既有模式）

**第 1 步（代码）**：`tools/deepseek_json_contract.py:74` 加平铺导入回退，照抄同文件 `:86-89` 的既有写法：

```python
try:
    from tools.semantic_selector_contract import preserve_patterns
except ImportError:
    from semantic_selector_contract import preserve_patterns
```

宿主机/测试仍走包导入，行为不变；容器平铺层走回退。风险极低：helper `tools/semantic_selector_contract.py` 全文 9 行、零 import 依赖（本会话已通读），平铺导入无连锁依赖。

**第 2 步（容器）**：给预算容器追加单文件 ro 挂载，与现有 18 个单文件挂载同一约定：

```
/Users/fangzengxing/zhijuan_spec_v1_4/tools/semantic_selector_contract.py:/app/semantic_selector_contract.py:ro
```

经 `docker_control.replace('zhijuan-workflow-20260922-live-budget-proxy-1', {}, [上述 bind], [], suffix='<新后缀>')` 重建；contracts/ledger/raw-api 既有挂载、env、网络别名由 replace 原样保留。**不要裸跑 compose 重建**（交接文档 §6 约束）。

**第 3 步（离线验证，实施后）**：重跑任务 1 的原样命令，期望输出 `True` 且 EXIT_CODE=0；再考虑真实调用。

### 5.3 实施时的已知风险（本勘察实测发现）

1. **改名后缀冲突（必踩坑）**：`docker ps -a` 显示遗留容器 `zhijuan-workflow-20260922-live-budget-proxy-1-before-gpt-20261011` 已存在（Exited 137, 9 天前）。`replace()` 默认 `suffix="-before-gpt-20261011"` 会因同名 rename 失败——实施必须显式传新后缀（如 `-before-semantic-selector-20261020`）。同时旧备份 `.runtime/gpt-all-models/zhijuan-workflow-20260922-live-budget-proxy-1.before.json` 已存在，replace 不会覆盖（`:38-41` 用 O_EXCL 语义）。
2. **restart 窗口**：replace 会 stop/重启预算代理（秒级）。当前 job 已停摆 RECONCILING、账本无在途预订，重启不产生计费副作用；但实施前应确认无其他任务在途（`deploy.py:17-18` 有现成的空闲断言可参考——注意该断言会因本 RECONCILING job 报错，故不能直接跑 deploy.py 全脚本，应只调 replace）。
3. **不直接 SQL 改终态、不删旧 run**：按交接约束经正常对账路径处理第二次任务；缺负向准入回执时保留未知状态并补证据机制（本次勘察已提供账本 0 命中作为"未发生计费调用"的证据）。
4. 备选方案（不推荐首选）：把整个 `tools/` 目录挂到 `/app/tools:ro` 可免去代码改动（`tools/__init__.py` 仅 71 字节 docstring，无害），但暴露全部 tools 面、偏离既有单文件挂载约定；重建镜像烘焙属重路径，风险最大。

## 6. 环境健康（任务 5）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| docker | `docker version --format '{{.Server.Version}}'` | Server 29.5.3，正常；`docker ps` 显示 10 个容器在跑，预算容器 Up 约 1 小时 |
| API 8000 | `curl -s -m 5 http://127.0.0.1:8000/healthz` | HTTP 200：`{"status":"HEALTHY",...,"model_id":"gpt-5.6-sol","api_configured":true,...,"checks":{"database":true,"queue":true,"author":true,"isolated_solver":true}}` |
| 前端 3002 | `curl -s -m 5 -o /dev/null http://127.0.0.1:3002/` | HTTP 200（1155 字节） |
| 预算 8650（附加参考） | `curl -s -m 5 -o /dev/null http://127.0.0.1:8650/healthz` | HTTP 401（无 token 被拒属预期，服务存活） |

无 docker/服务级阻断；唯一阻断后续阶段的是 §2 的预算代理 strict schema 导入失败（semantic rebind 调用无法准入）。

## 7. 未做与未验证

- 未实施任何修复（代码改动、容器重建、SQL 写入、对账操作均未做）。
- 未做任何 git add/commit/push；未触碰工作区其他未提交文件。
- 未验证 strict schema 修复后模型输出能否被采纳（需先修导入，超出本次只读范围）。
- PostgreSQL 查询全程 `SET TRANSACTION READ ONLY`；预算账本以 `?mode=ro` URI 打开，均只读。
- 本记录之外未创建任何文件。
