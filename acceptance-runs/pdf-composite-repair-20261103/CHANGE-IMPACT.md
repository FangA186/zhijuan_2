# DEV-25 本次变更影响

分支 main；HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；大量既有未提交修改保留，无提交/推送。

行为改变：原生 PDF 同页全文视觉补读；初稿必须对应参考题量、公共材料和作答形式；教师可显式选择原卷缺失题量策略；通用 Word 将组合题紧凑排版并保留全部公开节点书签。

直接模块：services/template_documents/source_pdf.py；contracts/template-structure-v1.schema.json；skills/template-structure-parser、draft-author；services/draft_first/reference_integrity.py、reference_contract.py、reference_policy.py、input.py、worker.py；通用渲染 composite_render、choice_layout、reading_layout、standard_typography、node_bookmarks、letter_layout、render_student、docx_helpers、text_tables、layout_versions、repository_artifacts；前端 DraftGuidanceCard、PaperNodeView。

兼容与迁移：schema 的 instructions / response_format 为可选字段；新生成冻结策略。缺失题槽位必须经用户选择，仍不能放行未读取页面。既有冻结试卷与原附件不重写，无数据库迁移。保留 Hermes 单一生产框架、学生公开投影、整型分值、检查失败不默认通过。

成本：原生 PDF 逐页 OCR 增加本地处理成本；本次真实生成和点选修改沿用已获用户授权，未循环无限重试。DOCX 转换产生的 PDF 不额外重复全页 OCR。

验证：53 项后端回归、最终书信相关 11 项、前端 11 项、构建、200 行门禁通过。教师真实点击生成/编辑/下载、390px 审阅只读、WPS 最终 7 页。详细步骤和缺口见 REPORT.md。

恢复：保留原会话与版本；修复试卷在独立会话。若需停用新渲染，应切换新任务的渲染策略，不能改写已有冻结文件。原生 PDF 布局绑定、准确字形 PDF 渲染、教学审批仍未完成。
