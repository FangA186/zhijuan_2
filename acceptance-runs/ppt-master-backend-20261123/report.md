# DEV-38 PPT 生成后端验收

2026-11-23，macOS arm64，main，HEAD 5dca92db，工作区含其他未提交工作。后端固定采用官方 PPT Master 6.7.3。GitHub 的 v6.7.3 引用与安装提交 622bf0148bca4f697b0184322c7e2aa2a04520a2 相符；从本地已有官方 Git 对象取出完整 Skill，保留 MIT 与署名文件。独立环境安装完成，官方 attribution_guard 通过。

## 验证

- 隔离 PostgreSQL schema 中使用真实 FastAPI 路由、数据库发件箱、worker 任务入口、dsh SDK、macOS 文件/网络沙箱及官方脚本。仅模型响应由回环的脚本化 SSE 服务提供，发件箱投递在测试进程内转交 worker。该测试未向真实模型提交演示简报。
- POST 创建和幂等重放返回同一任务，换主题沿用同键返回 409，仅一行待投递。未完成时下载 409；执行后状态 COMPLETED。二次投递不会调用模型。官方质量检查、原生导出和 postflight 成功，测试样稿含设计建议类警告。下载得到两页原生中文文字，PPTX 下载 MIME、ZIP、幻灯片关系、可编辑文本与哈希校验通过。
- 测试覆盖本机权限、显式授权、页数和未知字段校验、不可重复执行的未知结果、文件被修改后的拒绝、受限 dsh 策略。共 11 项通过。命令：`ZHIJUAN_PPT_MASTER_OFFLINE_TEST=1 .venv/bin/python -m unittest tests.integration.test_presentation_backend tests.test_presentations_backend tests.test_dsh_tool_policy tests.test_dsh_multi_protocol`。
- 重载前核对真实 PostgreSQL 无 RUNNING/QUEUED 和待投递记录；RabbitMQ 的 generation 队列无 ready/unacked。仅重载本项目 API 与 worker。OpenAPI 已有四个 presentation 端点，本机能力接口返回 installed=true。重载后 RabbitMQ 队列有一个消费者。未向本机正式队列提交演示任务。
- 真实模型的创作质量、用时、成本、复杂文件和真实 RabbitMQ 付费任务尚未验收。网页未改动。

## 调用记录

测试无效参数、以及在 API 尚未重载时探测未注册路由，触发项目既有的 AI 错误解释。该时间段有 22 条解释运行记录。截取回执时 3 条返回 32596 输入、1392 输出，共 33988 tokens；其余记录未返回用量，实际金额未核实。此次已将整个 PPT 接口命名空间的请求错误和演示任务错误改为本地处理。回归测试对调用全局解释器设置失败断言。此记录与模拟模型的演示生成联调分开。

## 影响与恢复

新增 Skill 安装器与锁文件、演示路由、任务/产物模块，扩展受限 dsh 策略及既有工作任务分发。无前端或数据库结构迁移；旧出卷任务保持原分发规则。发布、回退和接口约定见决策文档。本次遇到的工具参数、模拟模型夹具及 broker 远程控制检查问题已修正或改用只读队列检查。

[离线联调样稿](离线联调样稿.pptx) · [用量快照](error-explainer-usage.json) · [接口与接入决策](../../docs/decisions/2026-11-23-ppt-master-backend.md)
