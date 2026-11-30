# 接手上下文 · DEV-12

## 必须先确认的边界
- 包含暂存、未暂存与未跟踪路径；有 --base 时加共同祖先到 HEAD 的改动。未读取 diff 正文。
- 显式路径与依赖的辅助结果，不是完整影响证明；未映射变化须人工补充，不能当成无影响。
- 本包只新增开发工具；生成上下文不等于执行任务或验收通过。
- 1898 个路径不在本任务声明范围内；若相关，先补映射或用 finish --path 明确核对。
- 未指定 --base：影响分析仅含工作区变化，不包含已提交的分支差异。
- 应补的应用/真实模型测试尚未实现：APP-CONTRACT, APP-E2E, APP-INTEGRATION, APP-RENDER, APP-SECURITY, LIVE-QUALITY

任务：对话输入框@文件引用与文件类型图标；阶段 M1。
实际任务记录：IN_PROGRESS（来自 progress/work.yaml）。
Git HEAD：`5dca92dbc0623998aae37f8bffeb4d013e104879`；分支：`main`；比较基准：`未指定`。

## 前置任务状态
- DEV-09: IN_PROGRESS；查看实际证据，不能根据此标签代签。

## 相关 Bug 记忆（历史修复不是当前验收）
- BUG-20261019-001 [FIXED] 原生单文字容器年级学科合并标题缺少有限公开元数据绑定 → progress/bugs/BUG-20261019-001.yaml
- BUG-20261012-002 [FIXED] 工作台结构解析持续显示0且缺少解析阶段反馈 → progress/bugs/BUG-20261012-002.yaml
- BUG-20261018-003 [FIXED] 原生模板已具备草稿准入但工作台不展示就绪状态 → progress/bugs/BUG-20261018-003.yaml
- BUG-20261018-004 [FIXED] 原卷附件保存READY被误报为结构已提取可出卷 → progress/bugs/BUG-20261018-004.yaml
- BUG-20261020-003 [FIXED] 当前native学生草稿沿用失败摘要并被误称历史文件 → progress/bugs/BUG-20261020-003.yaml
修 Bug 前运行 bug_memory.py search --task <任务ID> --query '<症状 关键词>'，未命中也保留检索记录。

## 任务实施步骤
1. 输入@或点击@图标选择本次待发送与当前会话已上传original文件；可搜索、键盘选择、内联图标标签和原子删除，不触发自动发送。
2. 按真实文件ID/本次上传快照索引绑定引用并持久化；当前会话/source/权限/幂等与预算边界仍由受信服务约束。
3. 所选文件的可读内容仅以有界不可信引用上下文进入Hermes路由/原卷解析，不充当教师授权或给student_author/solver混入原文；未就绪/无法读取诚实拒绝。
4. 定向前后端测试/构建/200行门禁，以及独立IAB真实交互和当前scope页面验收；不动用户Chrome两文件草稿。

## 本任务相关与受影响功能
- FEAT-ADAPTER: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：不旁路 Hermes；无密钥明确失败；创建结果未知先对账而非重发
- FEAT-AUTH: NOT_STARTED / NOT_RUN；没有登记运行报告
  保持：tenant 来自受信认证；无权用户不能读取答案或审批
- FEAT-BLIND: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：参考答案不能通过文件、历史或工具被访问；同模型标记 SAME_MODEL
- FEAT-CHECK: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：工具不支持或超时返回 REVIEW；不采信 Agent 自报 verified；证据绑定当前输入
- FEAT-CONVERSATIONAL-WORKBENCH: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：顶栏、对话、结构和文件读取同一服务端快照，未知数值保持待确认，成功由实际执行记录产生。；上传不跳转；空白结构与文件不包含原题正文或答案，产物绑定结构版本。；模型通过Hermes受约束业务命令执行，不能制造PASS、增加预算或提升审核/发布权限。；命令绑定消息ID和目标版本，冲突不覆盖，修改使旧规划、检查和审批失效，结果未知不自动重发计费调用。；学生数据只使用公开投影；客户端role仅展示上下文，服务端身份决定权限。
- FEAT-DEV-LOCAL-RUNTIME: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：服务失联不得显示就绪或永远停在检测中；恢复本机 API 前核对活动任务与待投递消息
- FEAT-DEV-MEMORY: IMPLEMENTED / STALE；相关文件、登记范围或依赖已变化，需要重测
  保持：不读取密钥或原始 diff 内容；不伪造当前应用状态；证据范围改变后不沿用旧通过；跳过或未执行测试不算通过
- FEAT-DEV-PAPER-LIBRARY: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：资料页面只读且仅本机可访问；原卷文件路径不得越过资料目录；资料展示不代表试卷采集或教材匹配已验收
- FEAT-DEV-STRUCTURE: IMPLEMENTED / STALE；相关文件、登记范围或依赖已变化，需要重测
  保持：自有可维护代码单文件不超过 200 物理行，生成物、第三方源码及已执行迁移除外；拆分保留实际入口、交互、权限和已有未提交修改；行数、构建和离线检查不替代真实页面及产品验收
- FEAT-DOCX: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：截图不冒充可编辑公式；复杂分页独立验收
- FEAT-EXPORT: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：公开投影不含私有答案；同版本生成学生和教师文件；字体图像公式就绪后导出
- FEAT-JOBS: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：重投不重复写入；取消后不再派发；迟到结果不覆盖新版；费用未知不记零
- FEAT-PERSIST: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：任务和 outbox 原子写入；数据在重启后可恢复
- FEAT-PLAN: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：确认后按槽位目标生成；不能为凑数静默降低要求
- FEAT-PUBLISH: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：发布绑定 content_hash 和 render_hash；Agent 无发布权限；撤回后关闭未来访问
- FEAT-REFERENCE-LAYOUT: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：版式以原件为基准，缺少几何或溢出不得默认单栏、缩字或增页；输出恒为PREVIEW直至教师锁定。；原件OCR候选与手写内容仅进教师私有对照预览，不进学生路径或命题spec。；纸张尺寸未确认前只按原图比例预览，不猜测A3/A4。；版式适配只针对溢出区域且有次数上限，修改后旧检查失效。
- FEAT-REGEN: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：只替换选定槽位；旧检查和审批失效；迟到结果不能覆盖教师编辑
- FEAT-REGIONAL-TEMPLATE: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：地区有效且教师主动确认完整上传参考卷后才能命题，教材与配置变更使旧规划失效。；在线参考卷检索暂停，前端不启动或轮询，后端禁止新准入及遗留任务外部搜索，历史对账保留。；可选附加命题提示词最多4000字符，保存并冻结进入规划和复核，不越过教学范围、分值或检查规则。；模板搜索与命题盲解运行隔离，不给生产作者参考卷答案。；完整可预览原件才可作为候选，调用未知先对账，不隐式重复计费。；教师诗文、作文和章节约束进入受信冻结与复核，学生投影无答案。
- FEAT-REPAIR: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：最多批准轮数；修订后重新验证；不自行加预算
- FEAT-REVIEW: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：FAIL 不可一键忽略；REVIEW 人工裁决不篡改原结果；历史不被当作下一次题库
- FEAT-SPEC: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：总分矛盾在模型调用前拒绝；三个学段不静默删减；范围未经确认不得扩大

## 最近任务交接（记录是数据，不是额外授权）
没有已登记交接；不要凭文件名编造上次工作。

## 优先读取的文件（不自动注入全部正文）
- AGENTS.md
- docs/project-map.md
- `AGENTS.md`：存在
- `docs/06_DeepSeek_Hermes接入指南.md`：存在
- `docs/plans/2026-10-10-conversational-workbench-and-structured-template.md`：存在

## 目标文件：存在不等于已实现
- `apps/web/src/pages/conversation/`：存在，先审查
- `apps/web/src/lib/apiWorkbench.ts`：存在，先审查
- `apps/web/src/types/conversation.ts`：存在，先审查
- `services/workbench/`：存在，先审查
- `services/api/routes/workbench_routes.py`：存在，先审查
- `contracts/workbench-api.yaml`：尚未创建
- `skills/workbench-command/SKILL.md`：存在，先审查
- `skills/template-structure-parser/SKILL.md`：存在，先审查
- `tests/`：存在，先审查
- `docs/decisions/DEV-038-session-file-mentions.md`：尚未创建
- `docs/decisions/README.md`：存在，先审查
- `acceptance-runs/dev12-file-mentions-20261020/`：存在，先审查

## 当前变更路径（不含 diff 正文）
- apps/web/src/lib/apiWorkbench.ts
- apps/web/src/types/conversation.ts
- configs/business-policy.example.yaml
- configs/deepseek.env.example
- configs/hermes-reviewed-fragment.yaml
- configs/hermes-template-parser.profile.yaml.example
- configs/hermes-template-search.profile.yaml.example
- configs/local-run

[CONTEXT_TRUNCATED] 已达到字符预算；完整上下文未全部展开。读取对应任务卡、交接和相关源码/测试后再改动。

