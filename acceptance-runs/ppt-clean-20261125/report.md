# DEV-39 `/ppt` 页面统一知卷视觉风格与精简验收

2026-11-25，macOS arm64，`main`，HEAD `5dca92db`。按用户要求移除「参考样页」并去除独立蓝紫配色，全面复用知卷首页与工作台的同一设计语言（`workbenchTheme.css` + `workbenchEntry.css`）：

- **背景与顶栏**：复用 `#fafafa`（`var(--base)`）底面与首页同款 `.wb-paper-background` 对角横线/方格纸底纹；顶栏复用 `.wb-topbar` 与 `.wb-ppt-link`（`← 返回首页`）。
- **字体与按钮**：标题与首页「新建试卷」同规格（`34px` / `550` / `var(--ink)`），副标题 `14px`（`var(--muted)`）；主按钮「生成 PPT ↑」「下载 PPTX」「恢复上次提交」统一为与「开始出卷 →」一致的 `#24272b` 墨黑、圆角 `8px–9px`、hover `#3e444a`；辅助按钮与附件标签统一使用 `8px` 圆角、`var(--line)` 描边与浅青松绿（`#edf3ef` / `#2b5441`）微点缀。

## 验证结果（Chrome `158.0.8127.37`，`1440×900`）

- `.venv/bin/python tools/check_code_lines.py`：PASS（0 个文件超 200 行）。
- `cd apps/web && npm run build`：PASS（`tsc -b && vite build` 通过）。
- `node --test tests/frontend_presentations.test.mjs tests/frontend_workbench_chrome.test.mjs`：12/12 PASS。
- 桌面 Chrome 实测通过：无参考样页元素，附件上传与版式模板角色选择、表单校验、连点单次提交、离线 PPTX 下载校验及 409 错误拦截均正常，零未预期控制台错误与页面异常。
- 未测项：真实模型计费生成待用户确认后执行。

[首屏截图](ppt-hero.png) · [已附文件截图](ppt-with-files.png) · [已完成态截图](ppt-completed.png) · [浏览器记录](browser-result.json)
