# DEV-08 前端实现核对与局部修复（2026-10-05）

结论：本轮前端离线回归 OFFLINE_PASS；浏览器未验证，不能作为 APP-E2E 或正式产品验收。原 report-r5 为修前 FAIL 检查点；handoff004 的离线通过不能替代本轮证据。未调用模型、未启动生成、未发送审批或发布请求、未重启服务、未修改数据库、未提交 Git。

本轮沿现有 React/TypeScript 前端、公开题面合同和服务端版本回执修正边界。工作区基于 main / 5dca92dbc0623998aae37f8bffeb4d013e104879，包含接手前大量未提交实现，不能把当前 Git diff 全部归为本轮修改。

## 实证问题与处理

- BUG-20261001-047 复发：q1 本地改动删除其检查后，q2 保存的全量检查刷新会恢复 q1 的旧 PASS；保存成功但读取检查失败也可留下该题旧 PASS。保存前失败复现见 editor-before.txt（2/4 FAIL）。新增按题组的 dirty IDs，展示时滤去未保存题检查；保存/重构成功先清旧检查，再读取新状态。目录没有检查时明确显示“检查未知或已失效”，取消默认 PASS。失败保留本地文字，finally 恢复操作；异步重构只替换目标题，保留其他题本地修改。保存和重构期间编辑禁用。
- BUG-20261005-003：makePublicProjection 根级直接深拷贝 public，public 内额外 private/answer、选项或内容块上的私有字段可留在学生投影；子题还丢失 section/order/material metadata。print-before.txt 保留对此的失败断言。改为问题、子题、选项及 text/math/asset/table 内容块逐层白名单复制，只保留 public-question 合同字段，并保存子题结构关联与顺序。未知块停止学生投影。不改变服务端学生 API；这些仍是教师页面的学生预览。
- BUG-20261001-045 续修：canonical private.answers[].solution 中 asset 未进入含图门禁；FontFaceSet.ready 在字体失败时仍可 resolve。共享门禁补 canonical solution 扫描，字体就绪后检查 FontFace.status=error 并报错。保留所有含图、非 COMPLETED 的打印门禁。独立 iframe 只复制指定纸卷根，样式/字体各限 10 秒，错误可见且移除 frame，不能回退主应用打印。离线测试包含 stylesheet 失败、字体失败、字体超时、缺根与缺隔离窗口，不触发物理打印。
- BUG-20261005-002 前端部分：旧 ACCEPT 和 REJECT 记录都能将 REVIEW 计为 PASS 并显示人工准入。改为状态统计只依据当前检查，历史裁决只显示“未核验，不代表当前版本准入”；缺检查继续待检。受信身份与版本绑定审批尚未实现，签署和正式发布入口 disabled 并说明原因，处理器也不会发送对应请求。服务端部分由其他代理核对。
- 原048学生预览泄露迹象：当前 ExamEditor 的 Evidence 已按 !isStudentView 卸载，仅存在这一个调用方；本轮增加行为回归证明学生模式没有答案、盲解或检查证据组件，Canvas 只接收投影及空 answers。此处是教师页面预览，不证明真正学生 API 安全。
- BUG046版本令牌：当前 edit_revision 为 teacher API opaque string，PUT 使用读取时的原令牌生成 If-Match，body 排除 sidecar；缺/旧令牌无 GET 最新令牌或隐式重试。成功 candidate（含新令牌）直接传父 state，不再靠二次 GET 才更新预览。未往模型 schema 增加字段。
- DOCX仍未实现：入口保持禁用，当前未开放 handler 移除，未将旧 HTML.doc 作为 DOCX；既有 downloadDocx 旧函数保留兼容。A3选项更正为“大纸张”，不宣称没有实现的双栏对折。

## 验证与边界

| 范围 | 命令 / 方式 | 结果与证据 |
| --- | --- | --- |
| 全部既有及新增前端 Node 测试 | node --test --test-concurrency=1 tests/frontend_*.test.mjs | 68/68 PASS，0 skipped；all-node-tests.txt |
| 前端生产构建 | npm run build --prefix apps/web | PASS；build.txt |
| 维护代码行数 | .venv/bin/python tools/check_code_lines.py | 0 个维护文件超过200行；code-lines.txt |
| 本轮已跟踪修改空白检查 | git diff --check -- 对应前端/test文件 | PASS |
| 检索收据 | bug_memory.py search --task DEV-08 | projection-bug-search.json；初次共同检索亦生成任务收据 |
| 原失败验证 | Node组件handler、SSR及共享helper | editor-before.txt 与 print-before.txt；可重跑新增测试 |
| 实际浏览器 / desktop / narrow | 独立 Astra 代理负责 | 本报告未测，不计 APP-E2E |
| 数据库版本保存/并发 | 主代理与服务端负责 | 本报告只验证前端传原令牌，不代替数据库或 live HTTP验收 |

全量首次运行因原 frontend_spec_roundtrip 只传非合同 public {local_id, children} 与新严格投影不兼容而失败。将其夹具补足成合同必填公开字段，保留原私有评分/正确选项排除断言后重跑全量68/68。没有删除或降低安全用例。

地区/模板与语言门禁focused阅读：WizardFooterActions要求省市与匹配确认模板；语文按模板要求篇目/作文而不强制章节，普通学科需范围，最终范围必须主动确认。上述路径由当前全量Node对应确认/范围测试覆盖，浏览器与服务端完整能力仍待独立验收；此轮未据此宣称整条地区命题流程完成。

## 变更影响与恢复

直接影响：lib/projection、lib/printIsolation、exportSupport、ExportModal/Options、ExamEditor/Canvas/QuestionList、ExamPaperWorkbench、Review/ReviewChecklist，以及对应3个新增/扩展测试与spec roundtrip夹具。调用方为教师页面学生预览、打印、题目保存、审核清单。contracts和types未改，数据库、模型权限、预算与计费调用未改。恢复需按文件与本轮增量保留接手前修改，不能用整个工作区 reset。Notion同步与任务finish由主代理处理，本轮未改账本或任务状态。
