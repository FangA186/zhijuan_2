# DEV-11 semantic v2 后续开发核查

日期：2026-10-20。范围：语义重绑、冻结、学生公开约束、编号及正常重新生成入口。仅代码与只读现场核查；没有模型调用、生成、数据库写入、重启或提交。最终验收留待独立会话。

## 本轮修复

`semantic_selector_contract.py` 曾用独立正则给模型提示编号，与受信 `native_printed_labels.MAIN/SUB` 不一致：`1.25` 普通正文会被误要求 label_owner；`第 11．` 会被强制要求 null；source_prefix 还可能夹带题干而不是源编号。改为复用受信 MAIN/SUB，提示、编译、渲染共用编号语法；未放宽采纳校验。

新测试 `tests/test_semantic_selector_numbering.py` 修前3项FAIL，修后加直接调用方及编号相关回归共11项PASS。日志：`numbering-hints-before.log`、`numbering-hints-after.log`。修改文件62/30行，均低于200行。关联缺陷仍为 BUG-20261020-002，根任务统一追加本轮事件与Notion记录。

## 真实现场与链路

`live-source-audit.json` 来自本轮读取实际会话和原件，经正常 semantic_rebind_input 构建输入后只输出元数据，没有保存试卷正文。session v36 / structure v3，尚无 semantic_profile，不能宣称 v2 已采纳。

- source SHA256为 `d3e3244fac7e176dd271c5ed00c840d4d7121a1cd293a6758f6cd3dc8298c5e6`，学生分界 `xml-p141`；freeze_native正常重算通过。
- 当前仍旧绑定：p42/43→q11 prompt0/1、p44→q11 prompt2；p57–107仍挂q16、p109→q16 prompt44。因此材料位置的实际问题仍未解决，必须等真实模型提案严格采纳。
- 六张保留图为p36/rId12–15、p47/rId16、p62/rId17；p145/rId18和p157/rId19所在段落均exclude；semantic输入已移除所有exclude/blank正文及私有图片。
- v2编译源owner包含mg1/mg2与q13/q17/q20及其叶子；生成target map已从模型输入移除。三个复合标题分别与首叶共用s4:slot:3/8/13，投影按源阅读顺序分配prompt偏移，不进入材料父节点。
- `compile_semantic_rebind`经schema、原源hash/分界、action/原子数/图片形状/作用域冻结守卫，再过compile_profile、shape_closure、projection。compile_profile验证材料先于依赖、table/rating/response_blank角色、源编号、完整roles；输出逐原子双射。
- `attach_native_requirements`→template/blueprint→`author_slot/native_requirements`白名单→`component_shape_matches`和semantic诊断→`native_render_context`重验freeze→`render_native_generated`传入numbering_roles/components→公开原子穷尽渲染确已接线。作者得到角色/容量/编号约束，不得到源正文。真输出仍需逐页视觉复核。

## 正常后续入口（本轮未触发）

1. 打开 `http://127.0.0.1:3002/?session=90d500d0-2e7a-54d9-b98a-9e1150918887`，刷新核对当前任务。活动/RECONCILING会禁用“校正材料与表格绑定”。历史未知任务仅按经审查的业务恢复路径处理；不要SQL改终态。
2. 确认已解除当前链路阻塞后，由该按钮发一次真实重绑。页面实际调用 `POST /v1/workbench/sessions/{session_id}/semantic-rebind`；If-Match必须使用最新**会话版本**（不是structure版本），Idempotency-Key必须新建。失败或未知结果保留原run，不重发。
3. 真实返回后先核对profile version=2、源hash/分界/六图/原子闭包、mg1 p42–43→q11之前、mg2 p57–107→q16/p109之前，复合首叶、表格与编号。不得手工制造最终模型提案替代采纳。
4. 采纳经 `save_structure` 递增结构/会话版本，清除 confirmed_template/authorization/plan_id/generation_job_id，scoped template_selection清空、blueprint.confirmed=false，旧文件保留。页面引导卡重新核对现有教学范围后“确认并继续”；调用 `POST .../guidance`，target_version为最新会话版本、confirm_and_continue=true，此动作授权正常规划/生成，可能计费。本轮没有执行。
5. 新学生卷完成后按网页预览、Word下载、刷新与逐页复核路径独立验收。构建/离线检查不代签APP-E2E/视觉PASS。

只读命令：

```sh
curl -sf http://127.0.0.1:8000/v1/workbench/sessions/90d500d0-2e7a-54d9-b98a-9e1150918887
```

内部元数据若需复核，先 `import services.api.settings` 加载既有配置，然后 `WorkbenchRepository().get(session_id)` / `TemplateDocumentRepository().get_source_bundle(template_id)`；禁止打印配置或源正文。根任务可按本目录live-source-audit字段投影读取。

## 边界

符合：源hash/边界/公开投影、答案排除、严格校验、不旁路Hermes、保留旧证据。未做：真实v2采纳、重新生成、模型质量、浏览器与Word/PDF视觉验收；本报告不是DEV-11完成证据。没有重新跑历史全套已PASS离线集。

## 历史失败业务恢复独立审查

只读审查 `semantic_terminal.py`、UNKNOWN接入点及两份定向测试。初审要求补上持久化输出/反馈字符检查和task_ref绑定，已由reconciliation代理完成。最终审查未发现阻断：仅force显式路径、单semantic run、精确native schema503、native无输出无usage；拒绝已有提案/输出版本/结构/有效输出标记或非零received_chars；task_ref精确绑定job。事务锁session/source/job，要求job完整snapshot未变化、version CAS、当前源revision与freeze/会话版本/task归属一致；只写业务job失败，保留旧error/run及pending_unknown费用状态，无费用账本写入、无session版本改写。

本结论仅为DEV-035所界定的业务失败关闭，不是零费用证明。模型切换注意：当前恢复代码用当前runtime model匹配native run.model，若先将应用5.6切到6.1，旧5.6失败run会安全拒绝关闭；应先恢复旧run再切换，或经审查改为使用真正冻结的历史模型身份。已向root提示。
