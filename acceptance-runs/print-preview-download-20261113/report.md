# DEV-25 打印预览选择格式并下载

日期：2026-11-13；HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；main 工作区含大量既有未提交修改，均保留。本轮为用户明确要求的行为调整，不声明新 Bug 修复。

## 行为与影响
打印预览弹窗提供 Word 预览 / PDF 预览；点击只创建所选 student_docx / student_pdf 初稿产物，等待本次 artifact_id READY 后 fetch Blob 自动下载。处理中禁用重复选择，错误可见，下载失败可重新下载。未采用参考版式时明确说明使用标准初稿；已选版式沿用服务端规则。
直接路径：DraftWorkspaceTools.tsx、DraftPrintPreview.tsx、useDraftPaper.ts、lib/draftPreview.ts。调用方 DraftPaperStage，复用现有 artifact-jobs / paper / download 接口，无后端/schema/数据迁移，无模型授权、无正式确认或发布。旧版只读取 layout.job 的空提示不再适用于新入口。

## 验证
- npm run build --prefix apps/web：PASS，保留既有大包告警。
- node --experimental-strip-types --test tests/frontend_draft_preview.test.mjs：6/6 PASS。覆盖本次文件识别、过期、失败、轮询超时、网络错误、下载 HTTP 错误。
- 既有 draft_workspace/draft_layout/draft_panels/finalize_workflow：28/28 PASS，总计34项。
- check_code_lines.py：PASS，0 个自有代码文件超过 200 行。
- impeccable detect：两处变更界面无机械告警。
- 实际独立 Chrome headless（Playwright），localhost:3000 与真实 API localhost:8000，教师当前会话：从编辑入口点击打印预览，分别选择 Word/PDF，均收到真实浏览器下载事件并保存。请求只各含一个 kind，authorize_model=false、confirmation_id=null。数据库回读两个产物 READY、内容 v1；DOCX 43831 字节、PDF 229724 字节，文件容器/签名正确。
- 1440×1000 弹窗与 390×844 窄屏查看通过；窄屏框 x16/width358，按钮上下排列，未越界。截图 desktop.png/mobile.png。
- 关闭、刷新、重新打开后两个按钮仍可用，产物继续存在。
- 503 注入失败回放：出现错误并恢复按钮可用；浏览器 pageerror=0。failure.png/browser.json。首次检查在异步 finally 前立即断言出现测试时序失败；改为等待按钮状态后通过，没有修改业务代码放宽结果。
- 审核员/管理员实际角色选择：两项生成均禁用，可见“当前角色只读，请由教师生成文件”。仅验证客户端角色视图，不声称服务端认证安全全验收。

## 不变量与范围
符合：学生公开产物、不带定稿确认；无模型调用；按内容版本与本次产物匹配，失败/过期不当成功；不修改题目/分值/审核规则。不自动采用参考版式。
未测：原卷主要版式保留和逐页题图质量、真实打印机、所有学段、完整 APP-E2E 与产品签收；本轮验证的是生成下载交互，不代替教学或版式审核。生成文件仅保留本地证据，不上传 Notion。
回退：恢复本轮四处实现改动即可；已经生成的两份初稿保留，无不可逆迁移。

## 记录闭环与同步
finish已执行，仍FAIL：既有DEV-25 work_type=BUGFIX要求本轮Bug检索和bug_ids。本轮是明确需求调整，未修改旧Bug来冒充新修复。保留finish.log；整体任务不声明完成。Notion总览、原UI交接卡和原验证卡均追加本轮报告/交接并回读成功，总览交接数221、结构化报告61；本轮Markdown报告追加原卡，无新独立明细。全库历史缺口未重新审计。更新时第二个220替换未匹配，因为第一个全局替换已改为221，回读确认正确。
