# 让网页预览呈现下载文件的实际版式（实施与纵向验收）

2026-11-19 · DEV-25 · 实施范围见 [开发交接方案](../../../docs/plans/2026-11-19-download-faithful-preview-handoff.md)。本轮交付交接中"可先交付"的第一部分：**PDF 实际版式 + 打开 Word 入口**，以及 Word/PDF 格式切换；Word 在 WPS 的保真仍按交接列为待完成（缺无人值守 WPS 转换引擎）。

## 交付内容

### 前端：同一版本 Word/PDF 格式切换

`apps/web/src/pages/conversation/FinalizePreview.tsx` 与 `finalizeWorkspace.css`：

- 在"新版预览／定稿文件"视图内，当同一版本同时存在 Word 与 PDF 时，工具栏出现短标签 **Word／PDF** 切换；默认沿用教师上次核对的格式（`sessionStorage` 按会话记忆）。
- 一次选择统一决定：画面（`FinalizeDocument` 走 docx-preview 或 PDF iframe）、"在新窗口打开"链接、缩放／适宽工具是否出现、标注是否可用（仅 Word 可标注）。
- 切换格式后重新取对应 URL，PDF 用 `<iframe>` 直接展示真实 PDF 字节；Word 仍是 docx-preview 内容预览（非 WPS 版式，见下）。
- 未破坏现有"原卷参考／新版预览／定稿文件"三级视图、键盘方向键切换与批注流程。

## 纵向验收：网页所见字节 == 下载字节

实测当前会话 `2e357637-…`（状态 PAUSED，视觉复核待继续）的版式候选：

| 文件 | 来源 URL | 字节 | SHA-256 |
| --- | --- | --- | --- |
| Word 预览 | `layout-jobs/{job}/preview/0` | 44,346 | `65c4556e1f36e781e3cd5adecaa3105f8fa5b16f8cdc0042947bfaec8af94c82` |
| PDF 预览 | `layout-jobs/{job}/preview/1` | 250,529 | `736abc8d2c00f5a49e13a58422906960fe74d3bef69e2ca28eccebec5b710285` |

- 两份文件各连续读取两次，SHA-256 不变；响应 `Content-Type` 分别为 DOCX 与 PDF，`Content-Disposition: inline`。
- Word 预览哈希 `65c4556e…` 与交接中下载的 `student_docx (21).docx` 哈希一致，即**网页 Word 视图读到的就是将要下载的那份 Word 字节**。
- 前端 URL 即上述相对路径经 `api.resolveTemplateUrl` 解析；PDF iframe 与"打开 PDF 核对分页"、之后定稿下载的 `student_pdf.download_url` 都指向同一存储资产，字节一致由同一 URL/存储键保证（定稿工件路径 `draft-artifacts/{id}` 另做 SHA-256 完整性校验后才返回）。

## 边界与未验证项

- **Word 保真未达标**：网页 Word 视图是 `docx-preview` 的 HTML 近似（浮动表/行高会重排），服务端只有 LibreOffice；它不能被当作"Word 在 WPS 里的版式"。按交接，只登记"PDF 实际版式 + 打开 Word 入口"为已验证，Word 保真项标待完成，Word 侧保留内容预览并提供"打开 Word 预览／下载"入口。
- **WPS 视觉未做**：无无人值守 WPS 转换能力，未做"网页 PDF／WPS 打印布局"三方并排对照。要承诺 Word 兼容预览，需先落定 WPS 引擎版本/字体/纸张的转换方案（外部文档服务或采购授权属额外决策）。
- **浏览器未实测**：本轮仅通过 `npm run build`（tsc + vite 通过）与端到端字节核对；未在真实浏览器操作 Word/PDF 切换、缩放、刷新后的状态与网络请求，故不标记页面完成或 APP-E2E。
- 涉及渲染器/依赖决策与回退路径：新增前端切换不动服务端渲染身份，版本号无需变更（本次无生成器改动）。

## 代码路径

- `apps/web/src/pages/conversation/FinalizePreview.tsx`
- `apps/web/src/pages/conversation/finalizeWorkspace.css`