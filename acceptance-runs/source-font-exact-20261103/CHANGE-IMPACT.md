# DEV-25 原字体声明与服务器渲染分离

日期：2026-11-03。用户批准：Word 直接保留原卷对应字体，接收方安装该字体即可使用；预览和 PDF 的字体依赖由服务器处理。不嵌入字体、不替换为近似字体。main 工作区已有大量未提交内容，本轮未提交、未推送。

直接影响：draft_first 的 source_typography、template_fonts、template_typography、template_fields、render_template、layout_versions、layout_worker、artifact_worker、docx_helpers、word_quality；template_documents 的 source_fonts、font_staging、font_requirements、source_conversion；前端 DraftLayoutPanel/draftLayout；对应字体、渲染、质量检查测试。

- Word 不再重写为 Songti SC/Kaiti SC；保留源字体表、主题、分节与框架。转换器输出的有序字体串只取首个声明名称。动态内容按原字体角色生成，西文与中文声明分别保留。
- 删除上一轮添加的段落 12pt 右留边、行距缩减与强制禁用网格等格式覆盖。保留图片行高与显式题号的安全处理。
- 独立 Word 结构检查保留节点、图片、书写空间、页面几何检查；不依赖 PDF 可生成。
- draft PDF 调用 strict font preflight。缺字体报 MissingRenderFonts，Word 预览保留，质量 REVIEW；未放宽采用版式的 PASS 门禁。
- 服务端配置目录复制字体进入临时隔离目录，Linux bubblewrap/macOS sandbox 无需读取个人字体目录；本轮未部署 Linux，未购买、安装、下载字体。
- 版本提升至 draft-containers-20261103.8 / source-font-names-v3；历史内容、评分、绑定、确认、文件均未重写。
- 无模型调用、无数据库迁移。重启前检查无 RUNNING/QUEUED 作业，仅重启本仓库 API/worker。

验证：unit.log（27 项）、quality-tests.log（4 项真实转换的结构检查，测试样本文字明确使用现有 Songti SC，非原卷字体验收）、frontend.log（6 项）、build.log、code-lines.log。
实际页面：教师刷新预览、下载 Word、390px 审核员禁用、刷新状态保留。服务器缺少宋体/楷体，PDF 未通过；完整采用与六文件定稿链路未签收。Notion 原 Bug 卡 fetch 连接失败，保留待同步。
