# 参考卷选择入口美化（2026-10-07）

用户要求美化“上传本次参考卷（必填）”选择UI。唯一产品源文件TemplateUploadPanel.tsx改为圆角slate/indigo上传卡片，带文件上传图标、必填标记、选择说明、格式/数量/大小提示；主上传按钮在窄屏全宽显示。使用已有lucide图标，不新增依赖或拖放逻辑。

原生multiple file input仍真实存在，以透明覆盖层提供整卡点击及键盘焦点；aria-label、说明关联和可见focus ring保留可访问入口。文件选中后显示数量/重新选择提示的实现已保留，但本轮没有实际选择文件，不将该状态写成浏览器PASS。

source-delta.json比较接手前快照，现有文件state、验证与upload handler完全相同：类型/大小限制、预览、地区/教材、未知暂停重发和主动确认不变。后端、参考卷检索关闭策略、附加提示词与必填准入未修改。

前端构建PASS，既有直接相邻回归7/7 PASS0skip，全仓0维护文件超过200行；仅1文件91行，freeze SHA256为9c42d3fc98871d564bf35aea3d2e4b30bd5a042186214118e1a50b9c56fcd75d。用户中断后读取已完成日志，未重复运行通过的检查。

GPT-6-Astra high在新Chrome154/CDP9340、1440及390px实际检查卡片和按钮无横溢，空文件上传禁用，必填和限制说明可见；Tab可达真实input，2px焦点ring可见。Enter、Space和点击均触发input click，仅抑制最后OS chooser默认动作；没有读取或注入文件。详见astra/独立报告与新截图。

受原文件选择器边界限制，真实chooser、选N文件及长文件名状态未实测；既有7项mock只证明相邻确认/来源门禁，不冒认选中文件视觉已验。没有上传POST、模型、搜索、数据库写、服务重启或Git提交。本轮是限定视觉scope，不签整个DEV-08或APP-E2E。

handoff和finish.json记录本次收尾，任务仍IN_PROGRESS，旧业务验收证据只按原范围保留。

最终独立限定视觉scope PASS，网络455请求无写入/检索/8000，console和页面错误0；服务端ETag17/空提示词未变。产品源hash与freeze一致，任务finish记录PASS，不代签整套应用。主截图astra/card-desktop.png及card-mobile.png。
