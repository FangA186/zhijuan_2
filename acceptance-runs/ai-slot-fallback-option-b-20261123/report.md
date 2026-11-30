# 桌面端验收报告：方案 B 按需 AI 模板结构识别兜底（2026-11-23）

## 验收环境与角色
- **URL**：`http://localhost:3000/?session=f296c788-16c6-5ecf-afec-5c9e44f8504c`
- **后端**：`http://127.0.0.1:8000`（本地 launchd API + Worker）
- **视口**：桌面端 `1280×800`（按 2026-11-16 规则，仅测桌面/PC 端，不做窄屏/手机/平板测试）
- **角色**：`teacher`
- **计费调用**：`0` 次（真实预览 0 模型调用；非标准模板 422 与 `/recognize-slots` 通过测试路由拦截模拟）

## 验证步骤与结果

| 步骤 | 操作 | 观测结果 | 结论 |
| --- | --- | --- | --- |
| 1. 正常预览（真实后端） | 桌面浏览器打开编辑页并点击「Word 预览」 | `GET /v1/workbench/sessions/f296c788-16c6-5ecf-afec-5c9e44f8504c/draft-word-preview?content_revision=1` 返回 `HTTP 200`（`197,328` 字节）；状态显示「已发起下载。」；「用 AI 识别模板结构」按钮不出现（`count=0`）；0 控制台错误 | PASS |
| 2. 非标准模板触发兜底 | 模拟 `GET /draft-word-preview` 返回 `422`（真实 `normalize_error` 格式，`code=TEMPLATE_LAYOUT_UNRECOGNIZED`）后点击「Word 预览」 | 工具栏显示红色错误提示及紧邻的「用 AI 识别模板结构」按钮（见 `fallback_button_visible_1280x800.png`） | PASS |
| 3. 点击 AI 识别并自动下载 | 点击「用 AI 识别模板结构」（拦截 `POST /recognize-slots` 返回 `200`、随后放行真实 `GET /draft-word-preview`） | 发送 `POST /recognize-slots` 且请求体含 `{"content_revision": 1, "authorize_model": true}`；随后真实下载 `四年级上册语文第一、二、三、四单元练习卷_初稿_v1.docx`；状态更新为「已识别模板结构并缓存，已发起下载。」；兜底按钮自动隐藏；`PAGE_ERRORS=[]`，`CONSOLE_ERRORS=[]`（见 `after_recognize_download_1280x800.png`） | PASS |

## 自动化单测与构建
- `.venv/bin/python tools/check_code_lines.py`：`0 maintained files exceed 200 lines`
- `.venv/bin/python -m unittest tests.test_word_preview_ai_slot_fallback_b tests.test_word_preview_v2_shell_and_eq tests.test_word_preview_v2 tests.test_word_preview_v2_roles tests.test_word_preview_v2_styles tests.test_batch4_controlled_ai_and_replay tests.test_batch2_word_claims_integrity`：`33/33 PASS`
- `cd apps/web && npm run build`：通过（`tsc -b && vite build`，0 错误）

## 截图证据
- `acceptance-runs/ai-slot-fallback-option-b-20261123/fallback_button_visible_1280x800.png`
- `acceptance-runs/ai-slot-fallback-option-b-20261123/after_recognize_download_1280x800.png`
