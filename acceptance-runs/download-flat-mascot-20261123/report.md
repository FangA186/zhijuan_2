# 桌面端验收报告：下载页去掉标准排版与分步并接入 AI 调版式悬浮人物（2026-11-23）

- **URL**：`http://localhost:3000/?session=f296c788-16c6-5ecf-afec-5c9e44f8504c`（下载页）
- **视口**：桌面端 `1280×800`（按 2026-11-16 规则，仅测桌面/PC 端），角色：`teacher`
- **实测结果**：
  - 右侧「生成与定稿」已移除「标准排版」切换及编号分步（`NO_STANDARD_LAYOUT: True, NO_STEPS: True`），改为单步直接生成定稿试卷；
  - 右下角「AI 调版式」悬浮动画人物已接入下载页，点击可正常展开弹窗（`MASCOT_VISIBLE_AND_OPEN: True`），调版式后预览 URL 带 `layout_revision` 自动刷新；
  - `PAGE_ERRORS: []`，`CONSOLE_ERRORS: []`；`tools/check_code_lines.py` 通过（0 文件超 200 行）；`cd apps/web && npm run build` 0 错误。
- **截图**：
  - `acceptance-runs/download-flat-mascot-20261123/01_download_flat_with_mascot_1280x800.png`
  - `acceptance-runs/download-flat-mascot-20261123/02_download_mascot_popover_1280x800.png`
