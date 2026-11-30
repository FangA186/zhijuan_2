# 本机后端恢复与四库交接

日期：2026-10-15。用户报告手动kill后端，观察过约11 GB内存；授权恢复服务并更新计划交给另一agent。

检查发现8000 API不可达、主Worker和scheduler心跳过期。PG/MQ与模型网关仍运行；本地库zhijuan_local，待投递outbox=0，RabbitMQ generation队列ready=0/unacknowledged=0。历史RECONCILING作业2条保留。

恢复API使用现有launchctl的start-local.zsh --serve-api；恢复主Worker/scheduler使用tools/local_runtime.py start-generation。未重启健康前端、数据库、网关或DEV08独立环境，未新建模型任务。

验证：/healthz 200；/readyz 200且generation.ready=true，各组件ok；3002代理读取原会话200，版本仍v5。作业状态计数与重启前相同，outbox仍0。22:13左右RSS采样API103.1 MiB、Worker87.2 MiB、scheduler98.0 MiB。详情见after.json。

内存根因未诊断确认；重启后空闲采样不证明高负载无泄漏。约11 GB属于用户观察，未归因到某个进程。后续四库测试要求独立进程、并发1、进程树内存与无进展超时保护。

已更新主方案并新增四库交接：先核对安装PaddleOCR、Docling、Typst、MinerU，再逐个运行真实样卷；Java/Maven/docx4j不再安装。本轮没有安装其余三库，也没有再次发起文档推理或计费调用。
