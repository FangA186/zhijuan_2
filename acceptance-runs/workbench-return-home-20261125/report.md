# BUG-20261125-001 出试卷工作台返回首页验收

2026-11-25，macOS arm64，`main`，HEAD `5dca92db`。修复进入出试卷页面（`/?session=<id>`）后无法返回首页的缺陷：

- 顶栏非首页态将左上角「知卷」品牌改为 `<a href="/">`，并在右上角历史试卷、刷新状态旁增加「← 返回首页」入口（首页顶栏维持仅显示「PPT 制作」）。
- 从首页进入会话时用 `history.pushState` 写入 `?session=<id>`（会话内刷新仍用 `replaceState`），并监听 `popstate` 使浏览器后退/前进可在首页与会话间切换。

## 验证结果（Chrome `158.0.8127.37`，`1440×900`）

- `.venv/bin/python tools/check_code_lines.py`：PASS（0 超限）。
- `cd apps/web && npm run build`：PASS。
- `node --test tests/frontend_workbench_chrome.test.mjs tests/frontend_presentations.test.mjs`：14/14 PASS。
- 桌面 Chrome 实测（拦截 `POST /v1/workbench/sessions` 零写库，其余只读命中本机 API）：
  - 首页顶栏仍只有「PPT 制作」；点击「开始出卷」进入 `/?session=...` 后，顶栏显示可点击的「知卷」品牌链接与右上角「← 返回首页」；
  - 浏览器后退回到 `/` 首页，浏览器前进回到会话；
  - 点击「← 返回首页」回到 `/` 首页；直接打开会话链接后点击左上角「知卷」回到 `/` 首页；
  - 零控制台错误、零页面异常。

[工作台顶栏截图](workbench-with-return.png) · [浏览器记录](browser-result.json)
