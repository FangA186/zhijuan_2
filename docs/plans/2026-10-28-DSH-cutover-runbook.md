# DeepSeek Harness 切换与回滚运行手册

日期：2026-10-29。适用对象：执行 P4 切换的运维/开发。**本文不是已执行记录**；未完成前置验证前不得按本文切换。

## 1. 前置条件（缺一不可）

1. dsh 版本锁定为 `0.2.1-rc.3`，`ZHIJUAN_DSH_BIN` 指向已核验的 `dsh` 可执行文件（默认取 Electron 宿主路径）。
2. 已完成一次**已授权**最小真实运行：`solver` 与 `author` 各一次，确认
   - `turn/end` 终态与 `assistant/message` 最终输出可解析；
   - usage 在会话事件中的字段已核对，且账本代理 `task_ref` 能归属；
   - 取消表现为进程终止且迟到结果只读对账，不重发。
3. `/health` 的 `generation` 探测通过；usage 已能从 `assistant/message.data.usage` 归一化记账（不依赖旧 Responses 代理）。
4. 现有 `RECONCILING`/`UNKNOWN` 任务清单已导出；切换不重发任何旧任务。

## 2. 切换（2026-10-29 起默认已为 dsh）

`settings.agent_engine` 现默认 `deepseek_harness`，无需设置 `ZHIJUAN_AGENT_ENGINE` 即走 dsh。仍需在 API 与 Worker 的运行环境（不是 `.env`，`dsh` 会拒绝启动期受保护变量）提供：

```bash
export ZHIJUAN_DSH_BIN=/absolute/path/to/dsh
# 不要设置 ZHIJUAN_DSH_BASE_URL：留空即用 dsh 默认的 Messages 端点
# https://api.deepseek.com/anthropic。若自建 Messages 兼容网关，才填该网址。
export ZHIJUAN_DSH_API_KEY=...                            # 留空时回退 DEEPSEEK_API_KEY
export ZHIJUAN_DSH_STATE_DIR=/absolute/path/to/dsh-runs   # 每任务事件日志根目录
export ZHIJUAN_DSH_MATERIALS_ROOT=/absolute/path/to/uploads
```

dsh `deepseek-official` 是 **Messages（Anthropic 兼容）** 传输：误把 `ZHIJUAN_DSH_BASE_URL` 设为 `https://api.deepseek.com` 会 404；usage 由 `assistant/message.data.usage`（camelCase）归一化后记入账本，不依赖旧的 Responses 账本代理。

重启 API 与 Worker。`get_agent_runner(settings.agent_engine)` 随即可返回 `DshAgentAdapter`；`/health` 应返回 `engine: deepseek_harness` 与 `agent.engine_version: 0.2.1-rc.3`。

## 3. 切换后验证

1. `GET /health`：`engine=deepseek_harness`，`agent.health.agent_framework=deepseek_harness`。
2. 新提交一个最小任务：确认 `run_admitted → run_completed` 事件、`turn/end` 终态、usage 记账。
3. 取消一个运行中任务：确认进程终止、任务不得显示“已停止”除非 `get_terminal` 证明终态。
4. 重启 Worker：已 `UNKNOWN` 任务通过 `get_terminal` 只读对账，不自动重发。
5. 盲解：确认 solver 使用独立 `DSH_HOME`/工作区，且提示中无私有答案（`prepare_blind_input` 拒绝）。

## 4. 回滚

```bash
export ZHIJUAN_AGENT_ENGINE=hermes    # 默认已是 deepseek_harness，回滚必须显式设为 hermes
# 重启 API 与 Worker
```

回滚只影响**新任务**的引擎选择；已由 dsh 产生的事件日志与 `UNKNOWN` 记录保留，不自动重放。旧 Hermes 运行引用仍可只读对账。

## 5. 不变量（切换不得破坏）

- 不自动回落、不双轨默认：同一时刻新任务只用一个引擎。
- 不重发历史 `FAILED`/`UNKNOWN`。
- 学生 API 与产物不含私有答案；盲解隔离不靠提示词。
- 收据/费用未知记录为 `UNKNOWN`，不记为零。
- 浏览器未实测不得宣称页面完成。

## 6. 回滚判据

出现以下任一情况立即回滚：

- `/health` 显示 dsh 但 `generation` 不通过，或真实任务出现无法对账的 `UNKNOWN` 增长；
- usage 无法归属导致预算失控；
- 盲解可读到私有答案或跨任务材料；
- 取消后任务被错误标记为已停止。

回滚后保留现场（dsh 事件日志、`ZHIJUAN_DSH_STATE_DIR`），登记缺口，不删除证据。