# 英语听力音频参数化脚本接入与第 4 / 第 5 步界面验收报告

- 日期：2026-11-25
- 角色：教师（`u_local_teacher`，本地开发免登模式）
- 视口：桌面端 PC（`1440×900`）
- 服务：后端 `http://127.0.0.1:8000`，前端 Vite `http://127.0.0.1:5173`（仅验收期间临时启动，验收后已关闭）
- 计费/合成边界：本次验收**未触发**任何 AI 出题或 Edge-TTS 外部合成请求

## 自动化验证

1. 后端单测（29 项全过）：
   - `.venv/bin/python -m unittest tests/test_listening_tts_compose.py tests/test_listening_tts_audio.py tests/test_listening_tts_admission.py tests/test_listening_tts_script_params.py tests/test_draft_listening_script.py tests/test_generated_paper_render.py`
   - 覆盖：`slow_clear` 默认语速（`-12% / -20% / -20% / -23%`）、自定义百分比语速校验、`EdgeSynth(options)` 透传、16 秒试音音乐 + 3 轮 Mike & Amy 试听对话、逐题连续朗读（`item_first_repeat`）、每节/每段独立朗读遍数（1–5 遍）与文本覆盖、学生公开投影安全边界。
2. 前端单测（通过）：
   - `node --test tests/frontend_listening_audio.test.mjs`
3. 前端构建（通过）：
   - `cd apps/web && npm run build`
4. 代码行数门禁（通过）：
   - `.venv/bin/python tools/check_code_lines.py` → `0 maintained files exceed 200 lines`

## 桌面端浏览器实测（`1440×900`）

1. **后端读取修复验证**：修复 `services/draft_first/repository_read.py` 中 `_public_content` 遗漏 `'listening'` 字段的问题后，`GET /v1/workbench/sessions/{sid}/paper` 正常返回含 2 个听力小节的 `content.listening`。
2. **第 4 步（编辑 · 快速预览）**：
   - 工具栏在「调整分值」旁显示「听力音频」按钮。
   - 点击打开「听力音频快速预览」弹窗：原生 `<select>` 数量为 `0`（全部使用自研 `WorkbenchSelect`）；默认选中「慢速清晰（推荐）」、勾选「含考前 16 秒试音音乐与 3 轮试听示范对话」、4 项语速默认 `-12% / -20% / -20% / -23%`；展示两节听力文本、说话人标签及节/段朗读遍数下拉；切换第 1 节朗读遍数为「读 2 遍」后，段级下拉实时联动为「随本节（2 遍）」。
3. **第 5 步（下载 · 定稿与下载）**：
   - 点击顶部进度条「下载」进入第 5 步，右侧「生成与定稿」卡片下方立即展示「听力音频（MP3）」卡片（摘要：`慢速清晰（推荐） · 旁白 -12% / 英文 -20% · 含试音对话`，按钮：「调整参数与文本」「生成听力音频」）；完成定稿后在「定稿文件」视图同样展示该卡片并提供 MP3 下载入口。
   - 点击「调整参数与文本」打开弹窗，修改第 1 节遍数为「读 2 遍」并将英文女声语速改为 `-18%`，卡片摘要实时更新为 `慢速清晰（推荐） · 旁白 -12% / 英文 -18% · 含试音对话`。
   - 控制台错误数：`0`；HTTP >= 400 请求数：`0`。
   - 截图证据：[step5-listening-audio.png](step5-listening-audio.png)

## 清理说明

- 临时 QA 会话 `qa-listening-preview-001` 已从本地数据库清除；临时 Vite 验收进程已停止。
- 端到端 Edge-TTS 真实联网音频合成与 MP3 试听待用户本地点击「生成听力音频」实测（本次验收严格遵守零外部合成边界，音频合成链路逻辑与 FFmpeg 参数已由后端单测验证）。
