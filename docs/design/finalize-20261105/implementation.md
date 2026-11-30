# 第 4 步「定稿与下载」实现记录

## Overview

本记录只描述已批准的知卷局部页面实现，依据 [brief.md](brief.md) 与 [approved.png](approved.png)，不替换全站视觉体系。生产实现位于 `apps/web/src/pages/conversation/`：`FinalizeWorkspace` 组装页面，`FinalizePreview` 处理来源与标签，`FinalizeDocument` 加载真实文件，`FinalizeSteps` 编排操作，其第 1 步内的 `FinalizeLayoutChoice` 提供唯一新版排版选择，`FinalizeDownloads` 呈现逐文件状态；规则集中于 `finalizeState.ts`，组合命令集中于 `finalizeAction.ts`。

## Colors

局部变量来自 `finalizeWorkspace.css`：正文 `--final-ink: #183329`、辅助文字 `--final-muted: #586b62`、主操作 `--final-green: #07694e`、分隔线 `--final-line: #dce5e0`。白色面板搭配预览底色 `#edf1f3`；主操作 hover 为 `#06543f`。禁用控件使用 `#edf0ee / #69756e / #d8dfda`（背景/文字/边框），警告使用 `#fff7e8 / #8b4d06`，错误使用 `#fff7f4 / #8c3025`。这些是本页面事实，不升格为全站新增规范。

## Typography

界面继承现有字体，局部不声明新字体族。基础字号/行高为 `14px / 1.55`；页面标题 `25px/700`，面板标题 `18px/650`，步骤标题 `17px/650`，按钮 `14px/600`，辅助说明与格式链接 `12px`，状态标记 `11px`。600px 以下基础字号 13px、面板标题 17px、步骤标题 15px；1000px 以下页面标题 23px。文档内容保留独立渲染样式，不把界面字体强加给试卷。

## Layout

页面最大宽度 1600px；桌面为 `minmax(0,1.7fr) minmax(350px,1fr)` 双列，间距 24px，左侧预览、右侧三步操作。1200px 及以上操作栏 `sticky; top:0`。1000px 及以下改为单列，操作栏排第一、预览第二，间距 18px；600px 以下进一步收紧内边距、允许工具和页脚换行。所有步骤始终保留，等待原因紧邻禁用按钮。

预览区桌面高度 `clamp(460px,63vh,820px)`，1000px 以下 `60vh` 且最小 340px，600px 以下 430px；文档内部可滚动。窄屏预览工具栏吸顶，提供“查看新版预览”和“返回当前步骤”的双向定位。文档默认适宽，实际大小模式与 60%–300% 缩放仅影响在线显示；ResizeObserver 随容器宽度重算适宽比例。

## Elevation & Depth

主要面板用细边框区分，不新增重阴影。真实 Word 页使用 `0 3px 14px #1833291a` 轻阴影；预览工具栏和文档共享灰底。加载图标为 1 秒线性循环旋转，`prefers-reduced-motion: reduce` 下停用动画。

## Shapes

面板圆角 12px，主要按钮和排版选项 6px，说明块 5px，标签 4px；步骤圆点 29px，通过细竖线连接。主按钮最小高度 43px，预览标签 48px；600px 以下排版按钮与工具按钮高度至少 44px。焦点为绿色 2px 外框，按钮/链接/输入框外偏移 3px。

## Components

### 文件预览与排版

“原卷参考”只取匹配当前模板、非 supplementary 的原卷文件；“新版预览”取当前内容版本的预览；“定稿文件”只在已有可用学生卷文件时出现。缺文件显示真实空态，不用设计图代替试卷。标签支持左右方向键、Home/End、roving tabIndex；不可用标签明确显示“未提供/待生成”。左侧文件标签只读切换，不写入排版状态；唯一“新版排版方式”位于右侧第 1 步，仅影响新卷，使用 `aria-pressed`，只读或忙碌时禁用。此位置遵循 brief 的最新用户纠正，覆盖初始图。

DOCX 通过真实下载地址 fetch，再由 `docx-preview` 的 `parseAsync/renderDocument` 解析及渲染；失败显示可重试错误，卸载中止请求并清理观察器。配置关闭 altChunks 与字体嵌入解析（`renderAltChunks:false, ignoreFonts:true`），因此在线显示不代表原文件字体与打印分页保真；精确分页以 PDF 为准。PDF 用 iframe、图片用 img。原卷、新版、已确认学生卷各有明确标签。

### 状态与门禁

| 状态 | 直接行为 |
| --- | --- |
| 参考版式未准备 | 第 1 步主操作；第 2、3 步保留并说明前置条件 |
| QUEUED/RUNNING/RECONCILING | 禁止重复准备；RECONCILING 明确要求读取原任务状态 |
| 旧内容版本、旧渲染器或质量未 PASS | 不作为可确认预览，显示过期、更新或质量原因 |
| 可确认预览 | 内容版本匹配、COMPLETED、renderer_current、质量 PASS 且存在预览 |
| 标准版式 | 已选未过期的 standard_draft_v1；匹配内容/评分的学生 Word 草稿或现有内容确认支持 prepared 判定 |
| 确认前 | 内容须 EDITABLE_DRAFT；有分值模式须当前完整评分；还须勾选已核对，并处置本轮非 INFO 建议 |
| 确认后 | 确认匹配内容、评分及无分值模式，进入第 3 步 |
| 只读角色 | 可查看已有文件；排版、生成、确认与表单修改禁用，页面显示角色说明 |

任务、内容版本、评分版本或排版模式变化时清空核对勾选与建议接受勾选。当前步骤使用唯一绿色主操作；已完成/后续步骤使用次要或禁用控件。错误区支持“重新读取当前状态”。

### 一个确认动作与两个服务命令

`useDraftPaper.finalizeLayout` 按会话、采用任务、内容/评分版本、无分值模式和建议处置生成签名，并缓存 `createFinalizeAction` 闭包。请求冻结内容版本、评分版本和处置数据。尚未采用时，先以原会话版本发送 adopt（幂等键后缀 `:layout`），成功后读取会话及试卷，核对内容/评分仍匹配、所选版式来自该任务且未过期，再以最新会话版本发送 confirm（后缀 `:confirm`）。采用失败不会进入确认；采用后发现版本变化会提示重新核对，保留已完成采用。

同次挂载内相同签名重试复用闭包与待处理幂等身份；成功取得确认版本后重试不会重复采用。已采用版式或标准版式直接走确认。前端组合不替代服务端版本、质量、评分与权限校验，也不是把两个命令改为数据库原子事务。

### 部分下载

学生试卷、答题卡、参考答案与评分标准分别列 Word/PDF，共六种。只纳入当前确认 ID 与内容/评分版本匹配的产物；每项须 READY 且有 download_url 才显示下载链接。其余逐项显示待生成、生成中、失败或过期，错误信息不隐藏。

部分完成时已就绪文件始终可下载；任一 QUEUED/BUILDING 项存在时，展示“已完成 N/6”并禁止重复构建。空闲后“生成未完成的文件”仅提交缺少可下载结果的种类。只有六种全部 READY 且有链接才显示全套完成。生成参考答案可能调用 AI，不能因学生卷就绪就宣布教师文件完成。

## Do's and Don'ts

- 保留原四阶段上下文；本页只调整第 4 步，不改变题目、分值、源文件字体和导出质量标准。
- “原卷参考”“新版预览”“定稿文件”保持可辨；前端预览成功不代表版式、题目或答案验收通过。
- 状态图、真实命令和真实下载分别记录，不能互相替代。

### 验证证据及边界

证据目录为 [acceptance-runs/finalize-ui-20261105](../../../acceptance-runs/finalize-ui-20261105/)。本次文档读取了 JSON 与实现代码，不将静态阅读写成新一轮实测。

- [browser-states.json](../../../acceptance-runs/finalize-ui-20261105/browser-states.json)：GET 状态替身覆盖 empty/fonts/stale/unknown/ready/partial/complete，1440px 和 390px 均记录无横向溢出、无控制台错误。计费 POST 被拦截；这是浏览器状态与交互验证，不是模型生成验收。
- [confirm-network.json](../../../acceptance-runs/finalize-ui-20261105/confirm-network.json)：独立验收会话真实 adopt 与 confirm 均返回 200，目标会话版本依次为 1、2；确认绑定内容版本 1、评分版本 4。此证据只证明该会话组合路径，不替用户正式试卷作确认。
- [downloads.json](../../../acceptance-runs/finalize-ui-20261105/downloads.json)：六种真实用户文件下载的非零字节数与 SHA-256 记录；验收执行方已比对来源哈希。证明下载可达及内容一致，不证明答案正确、字体合规或打印排版通过。
- 视觉留档：[desktop-empty.png](../../../acceptance-runs/finalize-ui-20261105/desktop-empty.png)、[mobile-preview.png](../../../acceptance-runs/finalize-ui-20261105/mobile-preview.png)、[mobile-confirm.png](../../../acceptance-runs/finalize-ui-20261105/mobile-confirm.png)。

上述验证没有发起模型调用。既有全站视觉差异不在本次修复范围；DOCX 在线字体/分页限制仅作为实现限制记录，不作为未来试卷产物允许替换字体或降低版式要求的规则。


### 2026-11-06 预览语义与颜色专项

`docxPreviewStyles` 适配固定的 docx-preview 0.4.1：解除 linked counterpart 的自动继承叠加，保留显式字符样式颜色，直接 run 颜色优先。未带 tint/shade 的 themeColor 按文档主题在库的私有内存 XML 中解析并重新构建预览模型；带明暗变换的颜色仍沿用文件缓存值。仅修改内存预览，不写回 DOCX、不改第三方库，不宣称完整 Word 样式保真。

[report.md](../../../acceptance-runs/preview-color-20261106/report.md) 记录 17 项相关测试、构建与行数检查通过，以及 1440×1100、390×844 浏览器验证。新版设置仅在第 1 步出现，切换原卷/新版不改变设置；窄屏无外层横向溢出。[browser-results.json](../../../acceptance-runs/preview-color-20261106/browser-results.json) 记录当前卷黑色标题及测试文档的段落绿、直接红、显式字符蓝、直接格式优先、主题色均匹配，errors 与 writes 为空。本轮零 POST、无模型调用、定稿或文件重建；这是只读语义和预览颜色专项，不扩大为完整 Word/WPS 字体与分页验收。上一轮采用/确认及六文件下载证据仍仅适用于其已记录范围。
