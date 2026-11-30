# DEV-20 开发与隔离页面验证

结论：核心中断和输入修订功能已实现，API/Web已加载，当前任务保持IN_PROGRESS。真实付费上游中断与重新生成学生Word/PDF全链路未执行，不声明最终APP-E2E通过。

## 已实现

- 当前排队任务中断后持久化CANCELLED；运行中仅停止请求/RECONCILING，展示等待终态、禁止编辑。Worker安全点或“核对中断结果（不重发）”读取同一run的终态后才允许编辑。
- 旧UNKNOWN与费用保留。GET核对只保存白名单状态/用量，未采纳旧输出。当前generation resume的精确run核对不重放旧尝试。DB CAS禁止清除中断标识后复活旧任务，complete_slot拒绝中断后写入。
- 已提交要求文字、补充材料文本可修订；读取已解析材料、查看编辑前原文、取消编辑可用。原历史消息和原文件字节保留，编辑另存新版本及审计。
- 某文件可由补充资料改参考模板，原模板可改为补充资料。保存验证当前会话、READY原件、SHA、用途组合、长度；参考模板原件本身不在此直接编辑。切回补充资料仍可编辑暂存文字。
- 保存使旧结构、模板确认、蓝图确认和文件失效，但不发模型请求；教师另点“确认修改并重新解析（调用模型）”才复用上传路径形成新来源和新任务。新材料文本仍为untrusted_file_data，不能作为工具授权。
- 原版式绑定、语义校正、版式适配和原子结果应用等暂不支持安全中断的运行阶段明确禁用，未假装全阶段可取消。

## 本轮证据

隔离schema见test-environment.json；API8020、Web3020，独立文件目录，未启动Worker/Scheduler，所有模型transport仅指向GET假网关。未修改用户试卷数据。

- final-targeted-tests.log：37 tests、0失败、0跳过。含独立PostgreSQL事务、幂等、版本冲突、跨会话附件拒绝、文件SHA变化拒绝、审计、旧输出围栏与现有解析/命令/补齐回归。
- frontend-tests.log：18 tests通过；含保存不带模型授权、显式继续、编辑基于打开时版本、角色禁用及原粘贴/IME/@回归。
- build.log及code-lines.log：PASS，0维护文件超过200行。
- 浏览器1280×900实际中断排队任务、打开编辑表单、读取补充材料、修改要求与材料文字，交换两份DOCX用途，保存后刷新仍保持修订。edit-desktop.png。
- 390×844实际点确认，创建新parse任务；database-verification.json证明仅一条未派发outbox、新来源用途正确、原件SHA保持，补充材料修订随新job保存。该任务随后经页面再次取消，未运行模型。
- 另一RUNNING测试任务中断后仍RECONCILING；编辑禁用；点击核对只GET同一run的假网关cancelled回执，随后CANCELLED并开放编辑。stop-pending-390.png/final-edit-390.png，fake-gateway-get.log。
- 角色切审核员时新控制禁用；刷新保持已中断。390px scrollWidth=390，console warn/error为空；browser-evidence.json捕获当前会话GET200。跨导航的早期事件游标未覆盖全部POST，不冒称已完整捕获；API合同测试和真实数据库审计另行证明控制动作。
- 测试期间补齐页头“已中断”和禁用原因，保留早期截图作过程证据。临时viewport已恢复。

## 部署和未做项

实际API8000重载成功，Web3002已加载入口。deployment-verification.json：用户会话4e5fadc7-66d9-5676-992e-2cff5d4a6f1a仍v2，同一任务ID及QUEUED保持，未中断/编辑/重新提交。Worker/Scheduler现有进程未重启；仅观察到旧dev08服务，未擅自用其替代当前运行配置。

需在安全运行窗口加载当前Worker并验证真实上游停止、实际模型重新解析后的学生Word/PDF预览下载。不得使用DEV-17旧成卷补本任务证据。纯要求出卷DEV-18和平台模板库DEV-19仍未开发；本功能仍要求重新解析时选择有效参考模板。

额外回归test_template_stream_client_disconnect导入RUN_NAME失败，日志regression-tests.log保留；属于原有预算代理测试入口不兼容，本轮未扩大范围修复，未算通过。其他已列定向检查在最终改动后通过。

本次无真实模型调用；未提交、推送、清理Git或修改预算账。账号最近剩余93%，无低于5%停工条件。
