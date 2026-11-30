# DEV-11 串行解析资源保护离线验证

2026-10-15，macOS本机；执行Python为既有`.runtime/layout-poc/venv/bin/python`，psutil 7.2.2；未修改主环境、未加载四库模型、无计费调用、无浏览器行为变化。

新增`tools.reference_layout_poc.resource_guard`，默认总RSS超过6GiB、系统available低于6GiB、明确页面/阶段进展停滞超过600秒时结束本次私有解析会话。全仓库解析锁防止同包装并发；API/worker/scheduler通过`--observe-pid`逐项采样，绝不纳入停止目标。私有常驻supervisor只管理一个解析命令，不加载模型，命令结束后仍保持会话leader直到guard冻结并清理进程，避免父进程退出丢失孤儿后代。后代即使另建进程组，仍按私有session采集并冻结后清理。信号仅基于本次创建的leader与创建时间验证；不接受外部PID作为终止目标。

证据`controlled-limit/samples.jsonl`和`result.json`：轻量分配40MiB，注入30MiB停止线，采到峰值75,939,840 bytes，结果tree_rss_limit；停止2个受控进程，剩余活动进程0，verified=true，退出后available=6,286,442,496 bytes。数值是采样RSS和系统可用值，不是精确分配/释放字节或系统内存压力修复证明。默认1秒采样不能提供OS级不可越过的瞬时内存配额。

`tests.log`：10项真实轻量子进程测试通过，覆盖正常/非零退出、总树RSS、可用内存线、无进展、显式进展重置、串行锁、孤儿后代、新进程组及晚建孙进程、外部SIGTERM清理与证据保存、观测自身但不停止。测试注入短时间/小RSS阈值，不耗10分钟或6GiB验证。首次信号测试使用默认系统保护线，因当前available不足6GiB提前停止；保留`first-signal-test-environment-floor.log`，最终信号用例注入floor=0隔离验证取消。

运行命令（仓库根）：

```bash
.runtime/layout-poc/venv/bin/python -m tools.reference_layout_poc.resource_guard \
  --output acceptance-runs/four-library-20261015/paddle/guard-run-NEW \
  --progress-file acceptance-runs/four-library-20261015/paddle/page-progress \
  --observe-pid CURRENT_API_PID --observe-pid CURRENT_WORKER_PID \
  --observe-pid CURRENT_SCHEDULER_PID \
  -- .runtime/layout-poc/venv/bin/python tools/reference_layout_poc/paddle_trial.py \
  --output acceptance-runs/four-library-20261015/paddle/output INPUT
```

PID仅使用当前独立查明值；示例占位符不能照抄。所有证据输出目录须新建。下游解析器每页完成或可核验阶段完成后更新progress文件；任意日志输出、faulthandler堆栈不重置超时。未传progress文件时从命令开始累计600秒，适用于单页/阶段子进程；当前paddle_trial未接入该文件，接入责任留给解析实现代理。

限制：受控库不得daemonize或主动setsid逃出私有session；这是针对可信本地库的生命周期保护，不是防恶意程序的内核容器沙箱。SIGKILL或主机崩溃无法由Python finally捕获。采样/进程观察异常fail closed并执行清理；本次未证明四库真实样卷质量、全链导出或真实解析峰值。真实试验前需先确认系统可用内存重新达到默认停止线；不得为跑通而放宽默认值。

测试命令：

```bash
.runtime/layout-poc/venv/bin/python -m unittest tests.test_reference_layout_poc_guard tests.test_reference_layout_poc_guard_signals -v
```

全部新增自有代码文件均少于200行。未改paddle_trial或业务账本；主代理继续汇总DEV-11交接、影响与finish。
