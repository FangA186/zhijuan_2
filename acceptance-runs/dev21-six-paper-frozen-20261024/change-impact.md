# DEV-21 变更影响

用户授权为2026-10-24同源Schema、阶段分离和六组原件测试。保持当前用户工作树，不提交、不推送、不清理。原件、原有44题/蓝图、旧UNKNOWN和费用均保留。

直接修改：strict_schema_compile/conditions/scoped_output_schema、Responses网关、Hermes请求/最终结果解码、结构保存/对账、原生绑定准入/期限/状态、补全后续处理、工作台阶段面板。直接调用方的测试覆盖阶段编译、作用域、对账、冻结版本、retry与nativeworker。变更清单见代码哈希、Bug记录和DEV-058。

无数据库迁移、无新框架、无题库检索、无模型私有推理输出。Schema不支持的转换拒绝，保持原业务校验；旧完整输出仅核心结构重新独立校验后保留，未知及部分输出不采用。确认/版式审批、学生投影与最终生成权限不合并。

验证：regression.log（24项）、caller-regression.log（55项及13subtests）、frontend-tests.log（2项）、build.log；随后unknown-controls.log验证未知态编辑文案。全仓200行检查通过。独立六组新会话及源文件SHA在scoped-matrix.json，模型/后端哈希在schema-parity-live.json。浏览器证据包括1440桌面、390窄屏、审核员/管理员禁用、教师刷新状态及控制台检查。

范围边界：此处通过的是定向代码检查，不是六卷学生Word/PDF验收。已知旧DeepSeek forward测试与当前Responses实际传输不一致，DeepSeek未实测。旧matrix.json单卷未应用scope探针排除最终队列。测试详情和阻塞见report.md，不删除失败以提高成功率。

恢复：保留旧容器及共用原账本，不重置数据；共用源码挂载不是独立代码回滚副本。API状态文案更新时SSE阻止优雅退出，确认仅API停止接收后结束旧API进程，worker与模型运行不重启；恢复后重新读取状态。
