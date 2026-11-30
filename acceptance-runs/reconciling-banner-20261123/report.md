# 桌面端验收报告：任务中断提示横条精简（2026-11-23）

- **URL**：`http://localhost:3000/?session=f296c788-16c6-5ecf-afec-5c9e44f8504c`（桌面端 `1280×800`，`teacher`）
- **实测结果**：顶部中断提示已收成 1 句人话 + 1 个按钮（`上次操作意外中断，未扣费重发。` + `[恢复使用]`），旧的 4 个开发术语链接与「诊断信息」折叠区已移除；`PAGE_ERRORS: []`，`CONSOLE_ERRORS: []`。
- **构建与检查**：`tools/check_code_lines.py` 通过（0 文件超 200 行）；`cd apps/web && npm run build` 0 错误。
- **截图**：`acceptance-runs/reconciling-banner-20261123/banner_1280x800.png`
