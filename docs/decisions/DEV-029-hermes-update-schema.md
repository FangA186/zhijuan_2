# DEV-029 Hermes 更新与严格 Schema 容器路径修复

日期：2026-10-10。状态：ACCEPTED。

批准依据：用户明确要求拉取 Hermes 最新代码、重启项目并修复 `strict_schema_unavailable`。用户同时要求按仓库 Bug 流程先检索并记录，不调用模型或扩大到无关验收。DEV-09 保持 `IN_PROGRESS`。

## 选择与原因

将官方 Hermes `main` 固定到 `f925b01791fe052e7d55dc975750c0bd985aff91`，镜像固定为 `sha256:e9493e15ab4440a4dd0b985a48b9f06ca12dd48183040d9a1f14ea4af8740817`。上游该提交将正式运行依赖设在 Python 3.14；Python 3.12 镜像缺 `ruamel.yaml`，所以只把 Hermes 镜像升到 Python 3.14。现有启动脚本改用镜像内 `ruamel.yaml` 安全读写配置，避免增加 PyYAML 依赖。

严格结构解析与工作台命令角色沿用 `output_schema` 已解析出的 `path.parent` 读取各自 Schema。这覆盖仓库运行布局及容器把代理脚本挂载到 `/app`、Schema 放在 `/app/contracts` 的布局。Strict Schema 和预算预检 fail-closed 行为保持不变。

## 影响、验证与恢复

作者、盲解和 DEV-09 模板解析服务已按同一镜像 digest 重启；只读 `GET /v1/toolsets` 返回 200 且 `enabled=[]`，真实模型请求数为 0。项目重启报告记录 API、worker/scheduler 和前端 readiness。默认 CMD canary 在 `--network none` 与只读根文件系统下启动，并通过容器内 toolsets GET。

针对本次路径修复的无网络回归在仓库和模拟 `/app` 回退布局中分别加载 `template_structure_parser`、`workbench_command` Schema，结果通过。恢复时可将 Compose 镜像引用改回旧 digest `sha256:25f3374666b543fa94810427215c04b1fd7d570d5216dc61d7574fe39a495bc6`；旧容器已停止保留，角色配置和数据卷未迁移或清理。

证据：

- `install/hermes-source.lock.json`
- `acceptance-runs/conversational-workbench-20261010/hermes-update-schema-fix/report.md`
- `acceptance-runs/conversational-workbench-20261010/hermes-update-schema-fix/runtime-switch.json`
- `acceptance-runs/conversational-workbench-20261010/hermes-update-schema-fix/project-restart.json`
- `progress/generated/bug-search/DEV-09.json`
