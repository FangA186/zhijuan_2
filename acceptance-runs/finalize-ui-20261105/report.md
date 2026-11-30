# 定稿下载页设计落地与验收
DEV-25；开始2026-11-05，完成2026-11-06（Asia/Shanghai）。用户批准按本聊天UI图修改，参考docs/design/finalize-20261105/approved.png。

## 改变
左侧真实原卷/新版/定稿预览、直接可见的排版选择；右侧常驻三步。采用版式与确认定稿整合为一次显式用户操作，复用既有两个API、版本检查、幂等键和建议处置，不新增自动计费调用。每份文件单独显示Word/PDF状态，部分完成可立即下载。
新模块按预览、步骤、文件、纯状态和组合动作拆分，保留旧评分检查入口。详见brief.md和implementation.md。

## 真实浏览器与接口
环境：本机Vite localhost:3000、FastAPI localhost:8000、PostgreSQL；独立Chrome进程/headless Playwright，无需接管用户Chrome。
- 当前真实会话：教师进入第4步，真实DOCX加载；三个阶段和六份文件可见，刷新后仍可下载；desktop-live.png、browser-readonly.log。
- 独立验收会话bd945ee8-a91f-4e3d-ad55-5751ddf3d627：题面、评分和已完成版式映射仅用于隔离验证，不触碰用户原会话。勾选核对后一次点击→adopt HTTP200→确认使用递增版本HTTP200；刷新仍确认。confirm-network.json。
- 切换审核员，修改/生成控件禁用且有只读说明；预览与已有下载保留。实际teacher/reviewer视图操作，非权限后端全套渗透测试。
- 六个真实下载逐个点击，文件字节SHA256与服务端记录相符：downloads.json。未生成新的正式套件、未调用模型。

## 有界状态模拟
真实Chrome加载应用，GET会话/paper返回明确状态夹具；付费POST在浏览器拦截，不触达模型。empty/fonts/stale/unknown/ready/partial/complete七组：缺预览/缺字体/过期/UNKNOWN均不能确认；已完成四份时四个下载有效；全套完成六个下载有效；生成请求只提交一次。browser-states.json。
这些是UI状态与请求检查，不能计作新的模型生成端到端验收。

## 桌面、窄屏与可访问操作
- 桌面1440×1100；手机390×844。两种尺寸无页面横向溢出，无pageerror。
- 手机先显示步骤、预览在下方；“查看新版预览”与常驻“返回核对并定稿”双向跳转已点击核验。原生字号预览>700px纸宽在文档自身横向滚动，最多300%放大，不撑开页面。
- 键盘左右箭头切换文件标签、显式确认复选框、禁用原因可见。mobile-preview.png与mobile-confirm.png。
- Impeccable初次复核发现手机字号与返回路径两项，均修复；复核disposition: ship仅涵盖这两项整改。机械detector结果[]。

## 校验与边界
- 构建通过，只有既有大chunk提示；build.log。
- 19项相关前端检查通过：tests.log；200行检查通过：lines.log。
- 组合动作覆盖采用失败不确认、丢失响应复用同版本/键、并发内容变更拒绝确认。失败后只读刷新状态；切会话不暴露旧paper。
- 对照既有acceptance/minimum-cases.yaml的版本过期、角色禁用、导出证据要求：本轮对应UI与本地API范围符合；三学段整卷、真实新模型调用、公开发布与外部部署未测。
- Word在线渲染仅供查看，精确分页应打开PDF；未改变Word/PDF质量门禁、原字体或题目。
- 用户正式试卷内容、评分、采用和确认未改；独立验收会话作为记录保留，未清库。未提交/推送。
