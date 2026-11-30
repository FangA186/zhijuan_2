# 本地服务恢复检查（未恢复）
2026-11-05。用户授权恢复服务；未发送文件、未触发模型。

当前队列 generation ready/unacknowledged 均为0；数据库 outbox 待投递0。
旧任务9条RECONCILING、7条PAUSED，未改动、未重新投递。
worker/dispatcher 最后心跳为 10:22:36/10:22:30（北京时间），现有进程仍在但心跳失效。
调用代理容器运行中，内部状态503：budget_proxy_ledger_missing。
宿主 /private/tmp/zhijuan-workflow-20260922/budget 与容器 /ledger 均为空；原账本 acceptance.sqlite 缺失，容器无打开的账本文件描述符。
已检索仓库、临时目录、Downloads、Documents、Desktop与Spotlight，未找到可恢复原账本。
阻断：需要原账本备份；不新建空账本、不清零旧记录、不改UNKNOWN/RECONCILING，不绕过就绪门禁。
待恢复原账本后，核对现有Worker/调度器进程、旧任务不重发条件，并复验readyz与会话execution_runtime。

## 丢失原因调查
- 原宿主路径：/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite；/tmp软链接到/private/tmp，容器映射/ledger/acceptance.sqlite。
- budget目录创建于2026-09-22 18:12:26+0800；最近mtime/ctime均为2026-11-03 00:00:00+0800。
- 系统 /System/Library/LaunchDaemons/com.apple.tmp_cleaner.plist 设置Hour=0，运行/usr/libexec/tmp_cleaner。
- 该脚本在/tmp对本地普通文件执行-atime +3 -mtime +3 -ctime +3 -delete；目录名称不在排除列表。
- launchctl显示该系统清理任务已运行50次，最近退出码0，但未提供11月3日逐文件删除凭证。
- 11月2日23:45至11月3日00:15统一日志检索无匹配；shell history未命中账本路径。
- 结论：系统午夜临时文件清理是最有依据的推测；尚不能确认删除进程或精确删除时刻，目录时间不等同文件删除审计。
