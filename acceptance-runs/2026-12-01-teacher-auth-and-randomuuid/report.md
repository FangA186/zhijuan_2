# 2026-12-01 线上教师登录鉴权与 `crypto.randomUUID` 兼容验收报告

## 验收环境
- 目标地址：`http://49.234.197.7/`（Ubuntu 24.04 + Docker Compose 5 容器 + Caddy 80 同源反代）
- 视口与角色：PC 桌面端 `1280×800`；游客 → 新注册个人教师 → 退出登录
- 代码版本：`ffaf2c3c`

## 验证步骤与结果

1. **未登录态保护（fail-closed）**
   - 访问 `http://49.234.197.7/`：页面正常加载（`200`），顶部显示「登录 / 注册」，工作台区域显示「请先登录教师账号。」。
   - `GET /v1/workbench/sessions` 返回 `403`，`GET /v1/auth/me` 返回 `401`。
   - 控制台无 `crypto.randomUUID` 报错。
2. **注册并建立服务端会话**
   - 进入 `/login` → 切换 `/register`，填写姓名、邮箱与密码提交「创建账号并领取 30 点」。
   - `POST /v1/auth/register` 返回 `200` 并下发 `HttpOnly; SameSite=Lax` Cookie（`zhijuan_session`），页面显示「已登录，浏览器验收老师 · 体验版 · 剩余 30 知卷点」。
3. **进入工作台与新建试卷（验证 `randomUUID` 兜底 + 远端鉴权）**
   - 点击「进入出卷工作台」返回 `/`：顶部显示「浏览器验收老师 · 30 点」，`GET /v1/workbench/sessions` 返回 `200`，未出现 403。
   - 点击「开始出卷」：`POST /v1/workbench/sessions` 返回 `200`，成功跳转 `/?session=...` 并完整展示「准备材料」工作台；控制台 **0 条 `crypto.randomUUID` 报错、0 条未捕获异常**。
4. **刷新持久化与退出登录**
   - 刷新 `/?session=...`：登录态与会话均保持正常（`/v1/auth/me`、`/v1/workbench/sessions`、`/events` 均 `200`）。
   - 进入 `/account` 核对个人资料正确后点击「退出登录」，界面恢复游客态；接口侧同步验证登出后再次请求 `/v1/workbench/sessions` 立即恢复 `403`。

## 自动化测试与门禁
- `.venv/bin/python -m unittest tests/test_teacher_auth.py tests/test_wechat_auth.py -v`：5/5 通过
- `.venv/bin/python tools/check_code_lines.py`：通过（0 文件超过 200 行）
- `cd apps/web && VITE_API_BASE_URL=/v1 npm run build`：通过
