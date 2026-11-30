# 项目进展与资料看板

在前端开发服务中打开 `http://localhost:3000/project`，或点击教师工作台顶栏的「项目进展」。无需先启动 FastAPI，不会触发出题或模型调用。开发服务未启动时，在 `apps/web` 执行 `npm run dev`；使用项目现有 `.venv` 的 PyYAML 环境。

## 当前专项开发交接

- [PPT 制作前端接入计划 · Gemini 交接](plans/2026-11-23-ppt-frontend-handoff.md)（DEV-36、DEV-38）。包含已实现能力、四个接口、前端待办与验收清单。

- [有模板的 Word 预览原位编辑交接](../progress/handoffs/DEV-32--word-template-inplace-20261118.yaml)：结构不匹配时按题序复用原题库位，保留卷头、评分表与作文格；当前模板桌面下载与 WPS 第1页对照通过，另一结构模板增删题待验收。
- [正文对齐、作文格与阅读量交接](../progress/handoffs/DEV-34--page-flow-writing-grid-20261118.yaml)：阅读小标题/篇名/正文按模板功能段取样式，横线答题区保留，作文书写需求绑定模板格表只占一次空间，原模板阅读量进入命题输入；WPS 翻页与另一真实模板待教师复核。
- [原模板换题第二轮修正交接](../progress/handoffs/DEV-33--template-content-style-20261118.yaml)：章节文字收窄为标题与必要说明，当前初稿内容 v2；模板角色样式、续段缩进与选项同行列数生效，编辑页/下载/WPS 80% 对照通过，另一真实授权模板与定稿待验收。

- [英语听力结构化朗读稿与教师听力音频交接](../progress/handoffs/DEV-30--listening-audio-20261117.yaml)：结构化听力稿（男声/女声/读几遍/提示旁白）与 Edge-TTS 教师 MP3 已实现；真实模型出题质量与桌面浏览器端到端待验收。

- [Word 页眉页脚答案遗漏补修方案](handoffs/2026-11-14-word-header-footer-safety-repair.md)：第二轮复核发现非中文答案可绕过页脚检查；含完整结构审计、输出复验及Worker安全负例，待实施。

- [Word 原位换题首版返修方案](handoffs/2026-11-14-word-inplace-repair-plan.md)：独立复核已复现旧答案残留、局部格式丢失；包含署名闭环及完整验收要求，待实施。

- [原 Word 底稿局部换题：开发方案与 Agent 交接](handoffs/2026-11-14-word-inplace-replacement-plan.md)：DEV-25 待实施方案，先处理 Word；包含卷头保留、题目范围替换、安全打包、Word 独立下载与验收。

## 五个入口

- Bug 记录：搜索症状、报错、模块和任务；筛选待处理、已修复、复发，查看根因、修复、回归与同步状态。直达 `http://localhost:3000/project?tab=bugs`；维护方式见 [Bug记忆流程](../progress/bugs/README.md)。

- 功能与迭代：按已实现、进行中、未开始筛选，查看限制、实现文件、任务、依赖和不能破坏的行为。迭代页列关联会话检查点与源码提交。
- 任务与验收：实际状态覆盖原任务模板，保留旧 DONE 被纠正的原因；查看依赖和任务要求、历史报告范围及测试数量。
- 开发规则导航：用中文解释功能账本、任务、证据、交接和自动摘要；AGENTS 中的链接与现有路径动态提取。可只读查看开放文档。
- 目录与文件：按目录浏览和筛选文件名，显示用途、说明依据与关联功能。大目录每页 150 项；没有登记的用途明确标为推断。

## 数据从哪里来

当前状态来自 `progress/features.yaml` / `work.yaml`；任务合并 `execution/task-index.yaml` 与 `progress/extra-tasks.yaml`。交接来自 `progress/handoffs/`，报告来自 `acceptance-runs/`；只有功能登记的 last_evidence 按现有工具校验证据指纹，历史 PASS 不自动成为当前 PASS。

Bug 来自 `progress/bugs/BUG-*.yaml`，Notion回读映射在同目录 `notion-sync.json`。内容变动后自动显示待同步；同步由交付代理通过 MCP 执行，不是后台双向同步。

用途说明集中维护在 `progress/file-guide.yaml`。添加文件后会自动出现在目录树；如需准确说明，在该文件的 files/directories 中登记，不用修改页面代码。右上角刷新会重读账本；目录切换会读取当前文件列表。

产品方案版本、交接包版本、前端包版本分别展示。没有独立功能版本登记时，页面只展示可关联的检查点和 Git 提交，不编造 v1/v2。检查点保留历史原意；同任务关联不保证覆盖整个功能，记录时 HEAD 也不能证明当时改动已提交。

## 可读边界

仅本机同源 Vite 开发服务启用资料接口，生产构建不提供本页入口、资料接口或仓库快照。不把项目目录授权给生产命题 Agent。

正文限开发文档白名单，所有文字按文本渲染；凭据、符号链接、上传试卷、教材图片、原始日志和一般源码不开放正文。Git 内部、依赖、缓存、虚拟环境仅展示目录用途，不展开内部文件。该页面不是生产管理员权限系统，也不执行文档里的命令。
