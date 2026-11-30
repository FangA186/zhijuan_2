# 决策记录

一项重要决定一个文件，编号稳定。至少记录背景、已考虑方案、选择与原因、影响范围、迁移、回归、批准状态和后续替代关系。不得虚构审批人/日期。

新决定先 PROPOSED，批准后 ACCEPTED；被替换标 SUPERSEDED 并链接后继。记录解释“为什么”，功能状态仍以 progress/features.yaml 为准。不要把完整聊天或模型私有推理作为决策文档。

本目录新增 MEM-001 是本次开发机制选择的记录，不替代 M0 产品、架构与模型接入的正式审批。

当前代码维护规则见 [DEV-015：自有可维护代码单文件上限与目录整理](DEV-015-maintainable-code-200-lines.md)。

- [DEV-016：JSON出口部署一致性与盲解摘要长度](DEV-016-json-solver-output.md)

- [DEV-017：Hermes升级至v0.21.5](DEV-017-hermes-v0215-upgrade.md)

- [DEV-018：互斥评分档位与结构化答案单一来源](DEV-018-scoring-modes.md)

- [DEV-019 审核修订与本机教师输出流](DEV-019-review-stream.md)

- [DEV-020 原始供应商响应诊断](DEV-020-raw-provider-diagnostics.md)

- [DEV-021 具体考点分配与同卷重复检查](DEV-021-topic-diversity.md)

- [DEV-022 Hermes 规划 Agent 与持久蓝图任务](DEV-022-planner-agent.md)

- [DEV-023 干净检出与本地历史证据边界](DEV-023-ci-local-evidence.md)

- [DEV-026 地区模板检索与约束原创命题](DEV-026-regional-template-generation.md)

- [DEV-027 AI参考卷解析与试卷式编辑](DEV-027-ai-template-document-editor.md)

- [DEV-028 全流程对话与结构空白模板工作台](DEV-028-conversational-workbench.md)

- [DEV-029 Hermes 更新与严格 Schema 容器路径修复](DEV-029-hermes-update-schema.md)

- [DEV-030：知卷模型角色统一使用 GPT Responses 中转](DEV-030-gpt-responses-relay.md)

- [DEV-031 独立会话的对话命题与持久接续](DEV-031-session-conversation-generation.md)

- [DEV-032 待核对标记改为提示](DEV-032-template-review-advisory.md)

- [DEV-033 规划前补齐未知模板字段](DEV-033-planner-template-completion.md)

- [DEV-034 上传参考卷版式一致性](DEV-034-reference-layout-fidelity.md)

- [DEV-035 语义重绑准入证据与业务失败对账](DEV-035-semantic-rebind-admission-evidence.md)

- [DEV-036 显式新建语义校正并保留旧费用对账](DEV-036-explicit-semantic-new-attempt.md)

- [DEV-037 原生学生卷源文字占高保留](DEV-037-source-linebox-minimum-layout.md)

- [DEV-038 当前会话文件引用](DEV-038-session-file-mentions.md)

- [DEV-039 混合上传的参考卷与补充资料隔离](DEV-039-mixed-upload-purposes.md)

- [DEV-040 Word 矢量预览与结构解析能力边界](DEV-040-word-vector-preprocessing.md)

- [DEV-041 对话文件引用与真实分析状态](DEV-041-chat-analysis-progress.md)

- [DEV-042 长任务心跳与阻塞状态](DEV-042-worker-heartbeat-and-blocked-state.md)

- [原版式学生卷未知调用的显式替代与化学图字体恢复](2026-10-22-explicit-student-attempt-replacement.md)

- [工作台中断与输入修订](2026-10-23-workbench-interruption-input-revisions.md)

- [DEV-057 明确材料成员的反向关联规范化](DEV-057-declared-material-group-normalization.md)

- [DEV-058 同源结构契约与分阶段结果保留](DEV-058-schema-stage-contracts.md)

- [原版式学生卷局部修订与不可变产物](2026-10-26-native-student-repair-and-artifact-versions.md)

- [2026-11-01 初稿原生投影的无分值与来源未知语义](2026-11-01-draft-native-unscored-contract.md)：独立契约及防静默降级；原生生产接入仍未完成。

- [2026-11-02 初稿参考Word容器绑定与生产导出](2026-11-02-draft-container-layout-production.md)：动态题组、版本/失效、来源与安全边界；页面/WPS完整验收仍须独立记录。
- [2026-11-02 新建工作台默认先初稿](2026-11-02-new-session-draft-default.md)：新入口原子初始化、历史显式升级、旧题型别名与有限修复。

- [2026-11-05：调用账本统一使用 PostgreSQL](2026-11-05-postgres-call-ledger.md)：用户批准放弃丢失的SQLite历史，保留旧业务任务未知状态。
- [本地参考卷目录与按需读取](2026-11-06-local-reference-library.md)
- [教师主动查找公开资料](2026-11-06-public-web-materials.md)
- [初稿沿用参考 PDF 主要版式](2026-11-06-draft-pdf-major-layout.md)

- [文件解析默认使用本地 MinerU 并支持回切](2026-11-10-mineru-reader.md)

- [2026-11-11 参考卷 PDF 与 Word 整页视觉读取](2026-11-11-reference-page-vision.md)

- [2026-11-11 PDF字体回退](2026-11-11-pdf-font-fallback.md)

- [2026-11-11 四档整卷难度](2026-11-11-paper-difficulty.md)

- [2026-11-12 仅版式参考的分页判定](2026-11-12-layout-only-pagination.md)

- [第一步答题卡模板、题卡合一与风格比例](2026-11-12-paper-setup-options.md)

- [六步准备与独立 AI 出题](2026-11-12-six-step-authoring.md)

- [2026-11-12 参考卷取消固定12页限制](2026-11-12-reference-page-count.md)

- [2026-11-12 极简工作台与 GSAP 动效](2026-11-12-minimal-gsap-workbench.md)

- [2026-11-13 材料完成门禁、加载状态与内部SVG图像](2026-11-13-preparation-completion-and-svg.md)

- [2026-11-14 原卷排版逐页复核与有限修复](2026-11-14-layout-visual-review.md)：dsh 工具白名单、两轮暂停、显式续修、候选绑定及 PDF 阅读顺序。

- [2026-11-14 原Word底稿局部换题](2026-11-14-word-in-place-replacement.md)：`word_inplace_v1` 策略、卷头/命题人元数据、Word-only 不转 PDF 与回滚边界。

- [2026-11-16 DSH Office资源按安装布局发现](2026-11-16-dsh-office-resource-discovery.md)：兼容ASAR、稳定启动错误码与实际版本记录；不改变隔离边界。

- [2026-11-16 取消dsh本地请求次数封顶](2026-11-16-remove-dsh-request-cap.md)

- [2026-11-17 初稿绘图资产接入](2026-11-17-draft-diagram-integration.md)

- [2026-11-18 卷面作答位置按题目指令识别](2026-11-18-on-paper-response.md)

- [2026-11-18 初稿 Word 预览不设流程门槛](2026-11-18-draft-word-preview.md)

- [2026-11-18 有模板的 Word 预览必须在原模板上编辑](2026-11-18-word-template-inplace-preview.md)
- [2026-11-19 模板字号与正式学生卷来源](2026-11-19-template-student-word.md)

- [2026-11-18 章节可印内容、模板角色样式与选项排列](2026-11-18-template-content-and-style.md)

- [2026-11-18 正文对齐、作文格单次占用与阅读量输入](2026-11-18-page-flow-writing-grid-reading-volume.md)

- [手动配分与大题、整卷目标校验](2026-11-18-manual-scoring-limits.md)
- [2026-11-19 模板字号与正式学生卷来源](2026-11-19-template-student-word.md)

- [2026-11-23 PPT Master 后端接入](2026-11-23-ppt-master-backend.md)
