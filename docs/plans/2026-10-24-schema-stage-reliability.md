# 模型契约一致性与独立阶段

用户授权：2026-10-24明确要求统一模型Schema与后端、保留成功结构、分开版式/确认/未知，并对六组材料做完整出卷测试，不放宽校验。当前实施任务DEV-21，继承DEV-12的前期输入链路证据。

实现检查点：
- strict_schema_compile/conditions将有限判别字段的allOf/if/then展开成互斥anyOf；保留pattern、数组数量/唯一性等原约束；未知约束/无法证明互斥的oneOf显式拒绝，绝不静默删除。
- 两个原生图形契约为四种diagram_kind增加对应shape约束，后端未放宽。
- 初始结构解析明确structure_stage_only，版式绑定另一个任务；对旧完整响应的绑定错误，可在完整上游终态及核心结构独立校验通过后保留结构，绑定保持FAILED。
- processing_stages独立公开结构、绑定、确认、上游状态；旧结构保留不等于当前新原件结构已通过。
- 原生绑定允许在尚未创建规格行时冻结“行不存在”，后续出现任何规格行均视为上下文变化；不创建假规格、不授予生成/发布权限。

环境：已按原容器配置重建本地budget proxy，保持只读rootfs；旧容器停止保留，账本同挂载不变。新增只读模块挂载已写入Compose。六组全新会话在acceptance-runs/dev12-schema-stages-20261024/matrix.json，不重放历史UNKNOWN。

待完成：更广负例、实际浏览器两种宽度、完整六组绑定/确认/生成/原版式WordPDF/逐页预览下载。不可将解析完成算最终验收。

提供商边界：当前实际转发器为GPT Responses relay，text.format json_schema strict=true。DeepSeek仅保留旧工具序列化代码；官方strict需/beta且不支持minItems/maxItems。旧DeepSeek forward测试当前失败，必须记录不兼容，不能宣称换模型名即可运行。

2026-10-24后续检查点：实际Runtime/Adapter两层信封导致scope未触达网关的问题已补；六组最终新队列在acceptance-runs/dev21-six-paper-frozen-20261024/scoped-matrix.json，6次实际parser请求全部scoped=true，首组与后端Schema哈希一致。早期matrix.json单卷探针不计入。定向最终核心25项、调用方55项与13subtests、前端2项及构建通过。地理/九数结构和蓝图保留但版式门禁失败；一年级语文绑定UNKNOWN保留结构，八数解析UNKNOWN不重发；PDF候选未锁版。完整Word/PDF及逐页下载未通过，DEV21保持IN_PROGRESS，BUG-20261024-005保持OPEN。详见新报告和独立交接。
