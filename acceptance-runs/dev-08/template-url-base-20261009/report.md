# DEV-08：相对API地址导致原件预览崩溃

2026-10-09；仅一行共享URL解析修复，无子代理、模型调用或数据库修改。
根因：前端API基础地址改为/v1同源代理，resolveTemplateUrl仍把/v1直接作为new URL的base。JS要求base为完整绝对URL，原件/图片/页码组件渲染时抛Invalid base URL。
修复：先按window.location.origin把API base规范化为绝对URL，再解析资源地址。共享调用方TemplateDetails、TemplateOriginalPanel、TemplateEditorBlock、TemplateSourceReview均覆盖；旧绝对后端API地址保持兼容。
回归：新增可运行测试覆盖相对API、绝对API、原件链接、页码链接、已有绝对资源URL；PASS。Web构建/200行门禁/diff PASS。
真实Chrome：恢复第二步，点击查看原件与已有草稿、原件；实际第1页图片加载成功，地址为当前3002/v1/exams/templates/.../pages/1。1440×900和375×800均无Invalid base URL，图片正常。未编辑草稿，未上传、重新解析或确认；原解析FAILED和0分40秒耗时仍如实显示。
整体DEV-08保持IN_PROGRESS，历史记录门禁缺口不在本轮扩大处理。

项目finish已执行，仍FAIL：整份DEV-08历史变更交接覆盖及检索时序门禁未完成，本轮不伪造总完成。Bug046已同步Notion并回读。
