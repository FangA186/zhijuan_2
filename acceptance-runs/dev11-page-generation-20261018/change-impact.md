# DEV-11 本次变更影响

现有main共享未提交工作区，HEAD沿用既有检查点；未提交、推送、清库或迁移。已有大量其他任务改动均保留。当前用户授权学生卷实际开发与Hermes+GPT通道测试。

用户行为：网页上传参考Word后，由隔离解析角色生成原生容器绑定；确认要求后固定student_only，由Hermes仅生成公开题面，服务端受信图资产填入原生Word并转换PDF。页面区分原件保存、结构提取、失败及原生草稿就绪；同名多次上传按资产ID准确匹配。

影响范围：student generation/worker/adapter/strict schema/Skill、native manifest/图资产/Word及PDF渲染、workbench准入与快照、附件和任务状态UI。详细模块路径在任务target_files与本轮handoff scope_patterns；测试和证据分别由子代理报告记录。

兼容和成本：缺失mode的旧任务保持full，不对旧任务重解释；snapshot、规格和规划模式冻结且重放匹配。student_only禁private、solver/reviewer与正式发布；不伪造未执行检查。新模型角色仍经过Hermes、隔离和预算；用户明确选既有GPT中转。没有支付服务、答案预生成、题库/RAG或新的提供商。真实解析失败保留结果与已报用量，UNKNOWN不自动重发。

验证：各模块针对正向与失败合同、真实soffice PDF转换、模式/发布边界和前端构建已完成；本线程实际网页上传后发现图片源分类、附件状态和同名身份错误，先复现后修复，已保存截图。当前真实Hermes结构解析尚未通过原生绑定，最终学生Word/PDF、逐页排版90%以上和APP-E2E未通过。

本次不重做桌面/390px专项（用户明确免除）；原卷预览/下载/历史导航专项后置。同名附件修复仅是当前上传主链身份正确性的必要修补。

恢复：恢复本轮mode/native入口及UI变更即可；保留源文件、任务快照、全部费用和报告。不使用整仓reset。运行时保留原API/数据库/队列/预算容器与镜像，Worker/调度器由本地launchd加载项目环境。安全状态和正式发布门禁不得为通过验收而绕过。
