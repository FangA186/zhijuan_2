# DEV-24 当前试卷链路变更影响

分支main，HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879，大量既有未提交文件保留。

直接模块：requirements确认epoch；agent_runtime/dsh会话等待与运行事件；exam学生模式听力材料/明确翻译任务；workbench原生绑定、有效题槽、修订及文件生成；reference_layout嵌入空格、共享选项、学生边界、考试元数据、图片位置和PDF检查；前端ConversationFileCapsule教师材料状态文案。

新增listening-material-v1协议与生产Skill。调用方为当前student_only流水线、Celery Worker及本地scheduler；固定任务/模型输出不变更，重试通过原审计入口归档旧题，只派发确认失败的题槽。无数据库迁移、无新外部服务、无框架再次更换。教师材料保存独立私有目录并生成独立teacher_listening文件。相关测试覆盖角色注册、事件回执、未知派发拒绝、组件覆盖、编号、明确题型、源分析边界和无损图片重新定位。

规则变化按用户“主要版式保留”及“遇到当前链路问题修复至可下载”授权实施，决策见2026-10-29-embedded-gaps-and-listening-materials.md。题数/分值/范围/图文完整性及正式发布审核不放宽。没有使用伪造的相似度90分。

验证结果详见report.md和对应日志。实际Word/PDF下载已通过；未测全量回归、WPS/微软Word、390像素断点、教学准确性。异常来源绑定目前在最终渲染独立纠正，旧candidate实时预览仍有旧结构，后续应改进AI绑定入口；不扩大本次验收声明。

恢复：保留旧任务、源文档和历史题目版本；旧产物STALE可审计；不清库和不盲重发UNKNOWN任务。局部变更可在审查工作区后按文件回退，当前未提交，不应整仓reset。
