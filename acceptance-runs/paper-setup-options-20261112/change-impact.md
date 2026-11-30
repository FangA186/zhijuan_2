# 变更影响

DEV-25，FEAT-DRAFT-FIRST / FEAT-DOCX / FEAT-EXPORT / FEAT-SPEC / FEAT-REFERENCE-LAYOUT。

直接行为：第一步增加独立答题卡模板与题卡合一选项、互斥风格比例；新版本冻结设置；按模板生成答题卡和题卡合一文件分流。未配置时保持旧默认流程。

直接代码包括PaperSetupOptions/usePaperSetup、DraftGuidanceCard/Brief、apiDraftPaper/useDraftPaper、finalizeState/Downloads；后端input、question_styles、paper_delivery、answer_template_upload/render、visual_answer_template、raster_reference、artifact_worker、artifact保存/确认、snapshot投影。snapshot_files按职责拆出，保留原_files导入入口，满足200行限制。

模型/schema：新增answer_layout_reader有限视觉角色和严格JSON，走既有框架、模型与预算渠道，不增加工具权限。原draft_author Skill增加互斥配额和题卡合一作答区要求。接口契约见contracts/paper-setup-options-v1.yaml。架构依据见docs/decisions/2026-11-12-paper-setup-options.md。

无DDL迁移；新字段可选，旧试卷不追改。上传只存来源，不计费；定稿文件按模板绑定需要明确模型授权。未知结果保持RECONCILING。已有风格标记的语义不作为可信PASS。

验证：56后端测试/16subtests、24前端测试、构建、真实SQL/HTTP事务、三种源格式固定描述渲染、桌面/390浏览器与独立复核。详见report.md。

失败尝试：初版缺少晚到结果事务防线、答题卡失败状态收尾和二次作答区校验，独立复核后修复；旋转PDF先交换宽高，随后统一回与Poppler一致的MediaBox；空旧作答区在答题卡投影补足书写行，不改原题；前端回放关闭时未等待在途GET已修正。

恢复：回退本轮新调用入口及可选字段接入，保留历史模板和用户试卷，不清库、不重放旧运行。尚未验证真实AI读模板及风格内容质量。
