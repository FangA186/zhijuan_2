# 首页试卷系列背景桌面端验收记录

- 日期：2026-11-25
- 环境：本地前端 `http://localhost:3000/`（桌面视口 `1440×900`）
- 角色：教师默认工作台首页入口（未登录态与顶部导航栏展示；`开始出卷` 按钮处于可点击状态）
- 变更文件：
  - `apps/web/src/pages/conversation/WelcomeExamSheets.tsx`
  - `apps/web/src/pages/conversation/welcomeExamSheets.css`
  - `apps/web/src/pages/conversation/WelcomeExamBackground.tsx`
  - `apps/web/src/pages/conversation/welcomeExamBackground.css`
  - `apps/web/src/pages/conversation/WorkbenchWelcome.tsx`

## 离线构建与门禁检查

- `cd apps/web && npm run build`：通过（`tsc -b && vite build`，2.13s）。
- `.venv/bin/python tools/check_code_lines.py`：通过（`0 maintained files exceed 200 lines`）。
- 影响隔离：未改动 `.wb-paper-background`，定价页、登录页、PPT 页和账户页的既有背景样式保持不变。

## 桌面端实机浏览器检查

1. 打开 `http://localhost:3000/`（`1440×900`）：
   - 页面加载完成，控制台 0 报错、页面 0 异常、网络 0 失败请求。
   - 四周共 9 张多学科试卷卡片（数学选择题/几何图卷、语文作文格卷、英语卷、物理卷与电路/速度图像卷）按批准效果图环绕排布，含密封线、评分栏、SVG 几何与电路图示、作文方格，清晰无错位、无横向或纵向滚动条。
   - 中央主区域（文档图标、`新建试卷`、`选择材料，写下要求。`、`开始出卷` 按钮）四周留白充分，视觉对比清晰。
2. 按钮与交互状态核对：
   - `开始出卷` 按钮可见且启用（`disabled = false`），位置居中，悬停可命中，背景层（`pointer-events: none`）不遮挡点击；未触发计费出题或发布操作。
   - 点击顶部 `PPT 制作` 正常跳转至 `/ppt`（0 失败请求）。
3. 刷新状态核对：
   - 返回 `http://localhost:3000/` 并强制刷新后，首页与 9 张试卷背景正常恢复渲染，无控制台错误。

## 截图证据

- 桌面端实机截图：`homepage-desktop-1440x900.png`
