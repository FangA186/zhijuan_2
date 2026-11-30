# 托管API/worker漏读私有认证配置修复

2026-11-16，DEV-29，main/HEAD5dca92db，保留既有未提交修改。用户要求恢复原认证方式，不新增密钥、不修改私有配置文件。

## 根因与修复

历史凭据仍在.env.local，且与11月13日备份一致（仅比较一致性，不输出值）。工具启动load_dotenv读取.env和.env.local；API settings只读取.env；launchd直接启动API/worker时绕过工具loader，实际请求缺少凭据，返回DSH_PROVIDER_AUTH_FAILED/HTTP401。此前Office资源问题已通过，属于第二个独立根因。

新增services/runtime_env.py共享数据解析/加载函数；API、worker导入settings及本地启动工具使用同一逻辑。环境优先于.env，.env优先于.env.local；不覆盖现有环境变量，不执行shell或变量插值，保留连接串内部空格。ZHIJUAN_SKIP_DOTENV=1仍完全跳过；工具自定义env路径不混入项目私有文件。

材料任务保留已知认证错误码；已知认证失败使用现有明确提示，不额外调用AI解释。旧失败任务不回写，不自动重试。

## 验证

- before.log：修前API与工具loader对私有凭据加载结果不同，新增回归失败。
- regression.log：33项通过，覆盖共享加载、优先级/跳过/缺文件/自定义路径、冷启动API/worker/Celery、启动工具、适配器与错误投影。
- code-lines.log：0维护文件超过200行。
- auth_probe.json：使用原有凭据只读GET https://api.deepseek.com/models，HTTP200，configured_model_available=true。没有生成请求，未记录凭据或完整响应。接口依据 https://api-docs.deepseek.com/api/list-models/ 。
- entrypoints.json：在仅保留基础PATH/HOME等变量的新进程中导入实际API/worker入口，两者均能读取认证配置，只输出存在布尔值。
- 确认QUEUED/RUNNING为0后重载launchd API、worker、scheduler；未改变它们的服务参数，未重发UNKNOWN或FAILED任务。
- browser.json：实际浏览器1440/390以GET响应回放核对认证失败信息，不模拟成功、不写业务数据；POST0。该证据仅验证错误展示，不冒称原任务真实模型重试成功。

## 边界

本轮没有修改.env/.env.local、安装包、模型地址或原材料；没有发送材料理解/出题请求。HTTP200证明原凭据有效且加载恢复，不代替完整模型理解与后续出卷验收。原会话失败历史保留，用户可主动重试。DEV-29仍IN_PROGRESS。

记录闭环：finish PASS；本次Bug、原DEV-29与Notion总览写后回读，指纹登记。浏览器初次定位到隐藏记录区，改为定位可见提示后1440/390通过，失败日志保留。
