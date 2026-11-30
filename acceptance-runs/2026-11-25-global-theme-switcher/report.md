# 全局主题切换（跟随系统 / 浅色 / 深色）桌面端验收记录

- 日期：2026-11-25
- 环境：本地前端 `http://localhost:3000/`（桌面视口 `1440×900`）
- 变更文件：
  - `apps/web/index.html`（首屏渲染前防闪烁主题初始化脚本）
  - `apps/web/tailwind.config.js`（启用 `darkMode: 'class'`）
  - `apps/web/src/main.tsx`（启动时初始化 `initTheme()`）
  - `apps/web/src/lib/theme.ts`（`system` / `light` / `dark` 状态、`localStorage` 持久化、系统配色监听与跨标签页同步）
  - `apps/web/src/components/ThemeSwitcher.tsx`、`apps/web/src/components/themeSwitcher.css`（三态胶囊切换器与悬停提示）
  - `apps/web/src/styles/themeDarkBase.css`、`apps/web/src/styles/themeDarkPages.css`、`apps/web/src/index.css`（全站深色变量、主按钮反色对比、工作台与子页深色适配，保留试卷打印预览纸张底色）
  - 顶部栏全局挂载：`WorkbenchTopbar.tsx`、`PresentationEntry.tsx`、`PricingEntry.tsx`、`AuthEntry.tsx`、`AccountEntry.tsx`、`WorkbenchHeader.tsx`

## 离线构建与门禁检查

- `cd apps/web && npm run build`：通过（`tsc -b && vite build`，2.24s）。
- `.venv/bin/python tools/check_code_lines.py`：通过（`0 maintained files exceed 200 lines`）。

## 桌面端实机浏览器检查（`1440×900`）

1. **首页 `/` 切换与刷新持久化**：
   - 顶栏右侧显示三态胶囊切换器（`跟随系统` / `浅色` / `深色`），3 个单选按钮均可见、可点击、水平对齐。
   - 点击 `深色` 后即时切换为深色主题（`html[data-theme="dark"]`、`.dark`），首页试卷系列背景同步切换为深灰质感纸张，主按钮 `开始出卷` 为高对比度亮色底深色字。
   - 强制刷新页面后，`深色` 状态保持且无闪烁。
   - 切回 `浅色`、`跟随系统` 均正常响应；悬停 `深色` 按钮时下方浮出 `深色` 提示气泡。
2. **全站路由一致性核对（`/pricing`、`/ppt`、`/login`、`/account`）**：
   - 以上所有页面顶部栏均稳定显示主题切换器并同步保持 `深色` 选中态。
   - 卡片、徽章、输入框、表格、标签页与主次按钮对比度清晰，无白底白字或明显错位。
   - 未提交登录、付费或生成 PPT 等有副作用表单。
3. **控制台与网络检查**：
   - 全程浏览器控制台 0 报错、前端页面与静态资源 0 失败请求。
   - 注：验证期间本地后端 `:8000` 未启动，`/ppt` 与 `/account` 各自的后台数据请求（`/v1/presentations/capabilities`、`/v1/workbench/sessions`）返回连接中止，属后端未启环境状态，未影响前端主题渲染。

## 截图证据

- 首页深色模式实机截图：`homepage-dark-1440x900.png`
