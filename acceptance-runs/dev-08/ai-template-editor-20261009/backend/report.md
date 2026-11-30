# DEV-08 AI 模板编辑器后端复核

日期：2026-10-09。范围：模板文档 v2 API、来源覆盖/答案隔离、解析结果保存与采用。本后端未重放真实模型；root的首次真实run失败保留作BUG-014修前证据；用FakeParser在专用测试库执行集成写入；未修改 `source_*.py` 或前端。

## 本轮发现与修复

- `BUG-20261009-005`：修复来源账本标记为 `answer`、实际内容却只保存在私有 `unclassified` 时仍可通过覆盖校验的问题。答案必须存在于私有答案区；私有未分类内容必须逐项标为 `unclassified`，继续阻断确认。解析角色也不能自声明 `origin=teacher`、教师核对或排除来源；只有教师草稿路径能执行这些操作。
- 来源覆盖检查除了匹配source ID，也校验每个文本段提取原文能在对应公共正文/私有答案文本中找到；内嵌图像以source asset_ref被相应block真实引用为准，不强迫OCR或“未转写”技术提示原样进入卷面。未分类文本仍保留在私有review区，锚点要匹配source segment的asset/page/paragraph。
- `BUG-20261009-006`：晚到的成功解析结果与答案留在私有proposal；只有教师使用当前draft的If-Match显式采用，正常解析写draft和完成任务也由同一DB事务提交。
- `BUG-20261009-007`：统一将source bundle的`asset_id`投影成TemplateDocument v2所需的资产`id`，初始草稿与worker结果共用映射且不暴露storage_key。
- `BUG-20261009-013`：真实专库GET草稿复现缺失`_required` helper的NameError，改为明确404检查并保存回归。
- `BUG-20261009-014`：首次真实解析在第1/22段因provider schema与worker所需完整v2文档不一致而失败（3061 tokens已reported）。provider strict schema和worker后置验证现共用完整v2 schema compose；merge层级与full-v2骨架提示已补齐。
- 新增教师权限latest parse job metadata GET，刷新恢复只返回状态/错误/用量/draft版本/proposal_available，不返回source/proposal/answers；无解析历史返回404。
- DOCX原件详情若带`source_asset_id`，同时附上其转换PDF的分页preview URLs；来源定位未知时仍可通过同一原件入口查看完整转换卷面。
- Parser预算硬边界：health OOXML source为144 segments，`json.dumps(segments, ensure_ascii=False)`长度34569字符，原文text字段合计5827字符；按source_chunks实际每对象成本+64求和43497、最大单段454、最大chunk成本2196，当前2200字符chunk cap得到22 chunks。worker运行时实际source/context JSON最大2099字符（4000上限内，静态schema和shape骨架不计入source cap）。固定最多32次parser调用、每次90秒；source准备300秒、收尾60秒。admit deadline上限3240秒，source完成后收紧为300 + planned_calls*90 + 60；33 chunks在第一次模型调用前失败，不截断。
- API真实集成发现 `GET /template-documents/{id}/draft` 的 `_required` 未定义NameError，新增BUG-20261009-013并改为显式404处理。
- 派生资产读取回归：当前 `TemplateService.read_asset` 已从私有 source bundle 查找派生 PDF、页预览和内嵌图；增加定向测试确认既有教师资产 API 服务逻辑返回字节，storage_key 不加入草稿公开投影。
- 晚到成功解析结果：worker 原先只设置 `result_discarded` 并丢弃已付费的文档与答案。现增加私有 proposal 持久化与显式 CAS 采用接口。`GET /template-parse/jobs/{id}` 只公开 `proposal_available`，不返回 proposal 或答案。教师 POST `/template-parse/jobs/{id}/adopt` 必须带当前 `If-Match: "N"` 与 `{draft_version:N}`；事务会检查原件版本、CAS 更新草稿、私有答案版本、清除旧确认并使当前规划失效。成功返回新 draft，不自动恢复旧确认。

## 验证

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| Bug检索 | PASS；命中历史解析/隔离记录，未命中同根因记录 | `bug-search.json` |
| BUG-20261009-005修前复现 | FAIL按预期保留：没有抛出 `DocumentUnconfirmable` | `BUG-20261009-005-failure-before.txt` |
| TemplateDocument/模板解析/来源安全边界及旧解析回归 | 44/44 PASS | 命令：`ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_template_document_source_content tests.test_template_document_boundaries tests.test_template_documents tests.test_template_parser tests.test_template_parser_boundaries -v` |
| 专用PostgreSQL/API/worker并发集成 | 3/3 PASS | `zhijuan_template_editor_20261009_test`；FakeParser先严格校验schema，无模型key/计费。覆盖202+outbox/latest-job metadata、双chunk merge、CAS、私有答案、晚到proposal采用、旧确认/active plan失效、取消、失败保留、派生DOCX/PDF资产、33 chunk拒绝。 |
| 首次真实模板解析 | FAIL / 保留旧job | `acceptance-runs/dev-08/ai-template-editor-20261009/astra/live-first-attempt.md`；第1/22段schema mismatch，3061 tokens reported。旧job不重试，fresh native run等root重启budget cache/Worker后安排。 |
| 200行门禁 | PASS；0个维护文件超限 | `.venv/bin/python tools/check_code_lines.py` |
| 目标文件 `git diff --check` | PASS | `.venv/bin/python` 前述命令之后执行 |

## 当前边界

- 专用库集成执行前检查来源host/db，目标连接及每个数据库连接断言均为`zhijuan_template_editor_20261009_test`；收尾时pg-test job残留0，current selection/current job恢复原状态。
- 集成使用受控FakeParser，不代表真实Hermes/DeepSeek模型结果或Celery/RabbitMQ线上dispatch；Astra的source OOXML物理顺序与视觉报告另行记录。
- BUG-014的修后provider schema已通过静态strict-schema dry run和多chunk FakeParser验证；fresh真实模型run尚未执行，必须使用新job，不能重试旧失败run。
- 真实原卷语义质量、长卷结构归并和浏览器角色/窄屏行为未由本后端报告验收。
- 尚未执行本任务 `project_memory.py finish` 或 Notion 同步，由 root 汇总DEV-08全任务后处理。

## 2026-10-09 后续复验checkpoint

后续真实run推翻了上方“schema/merge修复后等fresh native run”的早期状态；以下为当前事实，以本节和`compact-map-checkpoint.md`为准。

- 五次全卷映射真实尝试显示不同限制：第一次schema/merge mismatch、第二次输出末尾多一个关闭符号、第三次4096输出帽截断（reservation 869已按Astra/provider receipt追加对账为TRUNCATED_OUTPUT并绑定真实13145 tokens；job仍FAILED）、第四次mapping schema拒绝两个`question_kind=mixed`值、第五次schema通过但source/结构归类不足（144 aliases中143个恰一次、缺一个，输出的结构概要不足以确认卷面）。旧结果均不回写/不采用；没有把期望题数作为生产oracle。
- 第六次使用parser-only thinking/high与受信32768输出帽的真实结果schema通过、覆盖144/144 aliases且无重复，但trusted tree validator拒绝section→section父层级。仅Skill补充schema已允许的parent矩阵，不放宽validator；root/Astra独立评估该generic prompt后再决定新key。真实结构正确性仍未通过。
- Parser预算现在由唯一system `Role:`标记路由，template_parser固定32768 output tokens / 180秒 / thinking high；其他role保持4096与原thinking配置。每个模型请求只由proxy/Python信任配置控制，source/user文本不能切换高预算Role。reasoning delta不转发或捕获。
- 流式finish_reason=length继续读usage，账本记TRUNCATED_OUTPUT、Hermes收到usage-only chunk和明确错误；worker持久RunResult.usage。UNKNOWN仍只允许GET既有run，绝不重新POST。`scheduler/outbox`现也扫描RECONCILING template_parse jobs、按退避bounded GET，提供显式recheck endpoint；专库FakeReconciler覆盖worker重启、成功hydrate、unknown、失败结算、取消late proposal和source revision校验。
- 当前本地解析/预算/role/reconcile定向测试115项全过；专用PG/API/Worker FakeParser/FakeReconciler集成9/9通过；bug_memory check、200行门禁及git diff --check通过。真实解析质量仍未PASS，等待Astra独立建议和root批准下一次调用；浏览器B02/页面布局由其他验收记录负责。
