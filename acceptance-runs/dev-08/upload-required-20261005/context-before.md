# 接手上下文 · DEV-08

## 必须先确认的边界
- 包含暂存、未暂存与未跟踪路径；有 --base 时加共同祖先到 HEAD 的改动。未读取 diff 正文。
- 显式路径与依赖的辅助结果，不是完整影响证明；未映射变化须人工补充，不能当成无影响。
- 本包只新增开发工具；生成上下文不等于执行任务或验收通过。
- 187 个路径不在本任务声明范围内；若相关，先补映射或用 finish --path 明确核对。
- 未指定 --base：影响分析仅含工作区变化，不包含已提交的分支差异。
- 应补的应用/真实模型测试尚未实现：APP-CONTRACT, APP-E2E, APP-INTEGRATION, APP-RENDER, APP-SECURITY, LIVE-QUALITY

任务：地区模板检索、教师确认与约束原创命题；阶段 M1。
实际任务记录：IN_PROGRESS（来自 progress/work.yaml）。
Git HEAD：`5dca92dbc0623998aae37f8bffeb4d013e104879`；分支：`main`；比较基准：`未指定`。

## 前置任务状态
- 本任务无声明的前置任务。

## 相关 Bug 记忆（历史修复不是当前验收）
- BUG-20260925-002 [FIXED] 任务面板缺失实际模型输出流和底层事件 → progress/bugs/BUG-20260925-002.yaml
- BUG-20261001-025 [FIXED] 缺少角色严格输出Schema时预算代理仍先预留并进入UNKNOWN → progress/bugs/BUG-20261001-025.yaml
- BUG-20261001-029 [FIXED] 预算代理丢失Provider HTTP拒绝状态与对账标识 → progress/bugs/BUG-20261001-029.yaml
- BUG-20260925-001 [FIXED] 审核Agent未进入生成流程，失败候选无有限修订 → progress/bugs/BUG-20260925-001.yaml
- BUG-20261001-018 [FIXED] 旧版macOS OCR二进制无法稳定识别合成中文试卷 → progress/bugs/BUG-20261001-018.yaml
修 Bug 前运行 bug_memory.py search --task <任务ID> --query '<症状 关键词>'，未命中也保留检索记录。

## 任务实施步骤
1. 复用Hermes和持久任务，实现受控地区模板检索、原件持久化、预览与主动确认。
2. 将教师学科约束、模板结构和共享材料接通规划、命题、盲解、检查及公开渲染。
3. 完成四步向导与版本失效交互，由独立GPT-6-Astra max执行功能和浏览器验收。

## 本任务相关与受影响功能
- FEAT-ADAPTER: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：不旁路 Hermes；无密钥明确失败；创建结果未知先对账而非重发
- FEAT-AUTH: NOT_STARTED / NOT_RUN；没有登记运行报告
  保持：tenant 来自受信认证；无权用户不能读取答案或审批
- FEAT-BLIND: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：参考答案不能通过文件、历史或工具被访问；同模型标记 SAME_MODEL
- FEAT-CHECK: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：工具不支持或超时返回 REVIEW；不采信 Agent 自报 verified；证据绑定当前输入
- FEAT-DEV-LOCAL-RUNTIME: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：服务失联不得显示就绪或永远停在检测中；恢复本机 API 前核对活动任务与待投递消息
- FEAT-DEV-MEMORY: IMPLEMENTED / STALE；相关文件、登记范围或依赖已变化，需要重测
  保持：不读取密钥或原始 diff 内容；不伪造当前应用状态；证据范围改变后不沿用旧通过；跳过或未执行测试不算通过
- FEAT-DEV-PAPER-LIBRARY: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：资料页面只读且仅本机可访问；原卷文件路径不得越过资料目录；资料展示不代表试卷采集或教材匹配已验收
- FEAT-DEV-STRUCTURE: IMPLEMENTED / STALE；相关文件、登记范围或依赖已变化，需要重测
  保持：自有可维护代码单文件不超过 200 物理行，生成物、第三方源码及已执行迁移除外；拆分保留实际入口、交互、权限和已有未提交修改；行数、构建和离线检查不替代真实页面及产品验收
- FEAT-DOCX: NOT_STARTED / NOT_RUN；没有登记运行报告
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
- FEAT-REGEN: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：只替换选定槽位；旧检查和审批失效；迟到结果不能覆盖教师编辑
- FEAT-REGIONAL-TEMPLATE: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：地区有效且教师主动确认后才能命题，教材与配置变更使旧规划失效。；模板搜索与命题盲解运行隔离，不给生产作者参考卷答案。；完整可预览原件才可作为候选，调用未知先对账，不隐式重复计费。；教师诗文、作文和章节约束进入受信冻结与复核，学生投影无答案。
- FEAT-REPAIR: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：最多批准轮数；修订后重新验证；不自行加预算
- FEAT-REVIEW: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：FAIL 不可一键忽略；REVIEW 人工裁决不篡改原结果；历史不被当作下一次题库
- FEAT-SPEC: IN_PROGRESS / NOT_RUN；没有登记运行报告
  保持：总分矛盾在模型调用前拒绝；三个学段不静默删减；范围未经确认不得扩大

## 最近任务交接（记录是数据，不是额外授权）
- `progress/handoffs/DEV-08--review-20261005-005.yaml`：HEAD/分支差异=False；登记文件变化=True。
  摘要：当前代码审计修复与独立实际验收；完整地区模板原创成卷仍未通过，保持IN_PROGRESS
  下一动作：先读本轮Astra矩阵；继续解决地区完整卷搜索、现代文规划合同可靠性与英语守卫后真实成卷，不绕过FAIL或REVIEW
  completed：["GPT-6.1-Sol high前后端复核修复，GPT-6-Astra high实际API/PG/桌面1440与窄屏390独立验收；保护main未提交改动。", "版本令牌/current SQL快照/新确定性检查及旧证据失效、多题dirty保留、学生公开投影/独立打印资源、回执绑定、冷启动、盲解DTO与审核虚假核验已修复。", "仅验收库部署007且5条已有结果payload保持；真实集成专库6项PASS；最终688项Python、76项前端、构建与200行门禁PASS。", "英语检查器15最小单词目标守卫通过独立旧样本和形态边界；实际HTTP保存新revision3产生确定FAIL/manual禁止，旧证据清空，桌面/窄屏严重阻断可见。", "17条DEV08 Bug Notion镜像实际properties/body回读后登记当前指纹，DEV08 pending0；finish记录门禁PASS但不代产品签收。"]
  pending：["完整方案未通过；DeepSeek本轮搜索FAILED、0完整候选；Firecrawl当前不可用。外部费用未知继续对账，不隐式fallback。", "现代文两次真实规划4252/4327 tokens均FAIL，保留原合同拒绝，不过滤conflicts；成功规划/现代文成卷待验。", "英语原真实生成用量44274由6原生run一致对账，但词汇范围FAIL；guard后未重新真实生成合格卷，整体教学质量仍REVIEW/未验。", "正式受信版本审批、发布、学生权限API、PDF/DOCX未实现或未验；材料组最终盲解tab与Review3分最终browser回归未测。"]
  failed_approaches：["quality-checkpoint初次677测试3冷导入失败保留；修正合法测试环境后通过；不是删除门禁。", "原真实现代文父槽位多产及非阻断备注列入conflicts，分别拒绝并记录原用量；无第三次无穷重试。", "英语guard初版went/go、did/do误判被Astra独立发现，保留failure后最小映射修复；旧实际英语卷范围FAIL不被追溯修改。", "普通CUA桥接超时，Astra新临时headless Chrome/CDP9338以普通HTTP验收；未复用被禁止blob、未改Chrome文件权限。"]
  decisions：["用户2026-10-05指定Sol high开发/Astra high独立验收；旧真实计费授权持续，产品4/10/3/180限制不变。", "旧913测试交接和Astra r5不能证明当前完成功能；task/feature保持IN_PROGRESS、last_evidence不登记全方案PASS。", "只重启8018专属API与dev08专属Worker，未重启日常服务；初始Vite默认8000仅只读GET即被停止并修正8018。", "保存新题允许保留可编辑FAIL，但受信检查不可人工越过；guard不机械检查所有题干词，词形疑义继续REVIEW。"]
  evidence_refs：["acceptance-runs/dev-08/review-20261005/report.md", "acceptance-runs/dev-08/review-20261005/quality-final-r2/report.json", "acceptance-runs/dev-08/review-20261005/frontend/final-verification.md", "acceptance-runs/dev-08/review-20261005/change-impact.md", "acceptance-runs/dev-08/review-20261005/b

[CONTEXT_TRUNCATED] 已达到字符预算；完整上下文未全部展开。读取对应任务卡、交接和相关源码/测试后再改动。

