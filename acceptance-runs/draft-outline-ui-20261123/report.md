# 桌面端验收报告：试卷目录 UI 固定宽度与排版优化（2026-11-23）

## 验收环境与角色
- **URL**：`http://localhost:3000/?session=f296c788-16c6-5ecf-afec-5c9e44f8504c`
- **视口**：桌面端 `1280×800`（按 2026-11-16 规则，仅测桌面/PC 端）
- **角色**：`teacher`

## 验证结果
- `aside.draft-outline` 实测几何：`width: 248px`（固定宽度，不随内容变化）、`padding: 20px 18px`、`border-radius: 10px`、`border-width: 1px`
- 目录标题栏正常展示「试卷目录」与「共 10 题」，过期提示文案已移除
- 点击「定位第5题」后 `aria-pressed="true"` 高亮正常、底部按钮切换为「修改所选题目」
- `PAGE_ERRORS: []`，`CONSOLE_ERRORS: []`
- `tools/check_code_lines.py`：`0 maintained files exceed 200 lines`
- `cd apps/web && npm run build`：通过（0 错误）

## 截图证据
- `acceptance-runs/draft-outline-ui-20261123/outline_desktop_1280x800.png`
