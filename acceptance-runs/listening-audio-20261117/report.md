# 英语听力结构化朗读稿与教师听力音频（DEV-30）

2026-11-17；main/5dca92db，保留既有未提交现场。用户批准的计划见 `docs/decisions/2026-11-17-listening-script-and-audio.md`。

## 实现

- 契约：新增 `contracts/listening-script-v1.schema.json`（speaker NARRATOR/FEMALE/MALE、genre sentence/dialogue/passage、read_count、pause_after、opening/sections/closing）；`candidate.private.listening_script`、`listening-material-v1.script`、`paper-content-v1.listening`、`draft-generation-v1.listening` 复用同一结构，candidate 内联 `$defs` 有同步测试。
- 生成：`skills/listening-material-author` 与 `skills/draft-author` 改为输出结构化听力稿；dsh 提示词同步；`services/exam/listening_policy.py` 提供扁平化、带说话人转写、泄漏检查；旧纯文本只读兼容。
- 规格参数：canonical `listening_config`（sentence/dialogue/passage 各 1..3 遍，缺省 1/2/2），初稿与旧考试两条链路都写入冻结规格；前端“听力设置”提供读几遍下拉。
- 合成：新增 `services/listening_tts/`（options/narration/events/compose/audio/synth/identity/jobs/worker/admission/projection/storage/assembly），Edge-TTS 逐段缓存 + loudnorm + 试音音乐 + 拼接，产物仅 `teacher_listening`；新增 `listening_audio` 异步任务与 `POST/GET /v1/workbench/sessions/{id}/listening-audio`，下载路由支持 `audio/mpeg`。
- 教师稿：`services/draft_first/listening_script.py` 渲染结构化 Word（旁白/男声/女声 + 读 N 遍），新增 `teacher_listening_docx/pdf` 定稿文件；前端定稿页新增“教师听力音频”面板（语速、提示旁白编辑、生成、试听、下载）。

## 验证与证据

- 新增/相关离线单测：
  - `tests/test_listening_structured_script.py`（12 项）：契约、candidate 接受结构化/拒绝旧字符串、同步、扁平化、转写标签、读遍数、检漏、规格字段与 allowlist。
  - `tests/test_listening_tts_compose.py`（8 项）：读遍数按冻结配置展开、默认值、旁白覆盖、默认卷头占位符、旧字符串拒绝、过短产物拒绝、选项与旁白校验。
  - `tests/test_listening_tts_audio.py`（6 项）：存储键/大小防护、真实 ffmpeg 静音/音乐/拼接、准入规则与身份稳定。
  - `tests/test_listening_tts_admission.py`（5 项）：读遍数缺省、草稿内容版本读取、无朗读稿拒绝、旧考试槽筛选、跨会话拒绝。
  - `tests/test_draft_listening_script.py`（5 项）：听力要求判定、结构化校验、答案用语拒绝、paper content 承载、教师稿说话人与读遍数。
  - `tests/frontend_finalize_listening.test.mjs`（3 项）：定稿文件组包含教师听力稿、非听力卷不新增、题卡合一仍保留。
- 既有相关回归：`tests/test_draft_*.py`、`tests/test_listening_*.py`、`tests/test_material_understanding*.py` 共 228 项通过、33 子测试；其中 1 项 `test_draft_exact_fonts.py::test_word_artifact_saves_even_when_pdf_font_check_fails` 为既有失败（与本轮改动无关，见“失败记录”）。
- 真实音频样例：`gen_audio.py` 用真实 Edge-TTS 与本地 ffmpeg 合成 `synthetic-listening.mp3`（1 分 23 秒，2,010,008 字节，25 事件 / 14 语音段 / 1 试音音乐 / 10 静音段），证明分段缓存、归一化、音乐与拼接链路可用；不依赖模型。
- 构建与门禁：`apps/web npm run build` 通过；`tools/check_code_lines.py` 0 个文件超 200 行。
- 桌面浏览器冒烟（Playwright/Chrome for Testing，1440×1000）：打开 `http://127.0.0.1:3000/`，标题与首页正常，`pageerror=0`、失败 `/v1` 请求=0，截图 `browser-landing.png`。仅证明打包产物可加载；听力设置/音频面板的页面级操作仍未实测。
- 接口冒烟：重载 API/worker/scheduler 后 `GET /v1/health` 200；`POST .../listening-audio` 传未知任务返回 422；`GET .../listening-audio` 返回 404（当前会话无音频），路由与错误结构正常。
- 全量离线套件：2613 项、52 failures/189 errors/4 skipped（PASS 未达成）。逐类核对：大量 ERROR 来自净化环境未设置 `DATABASE_URL`（如 `test_workbench_controls`）与既有工具 API 漂移（`tools/live_budget_stream` 无 `output_chunks`、`live_budget_evidence` 参数变化）；FAIL 集中在 budget/proxy、Hermes 传输、模板检索与教师要求等既有模块。新增 listening/tts/草稿听力用例不在失败清单内。全量日志见 `tests.log`、`offline-report.json`，暂不作为本次交付通过证据。

## 未测与边界

- 真实 dsh 生成结构化听力稿的成功率、内容质量、图/文一致性与整卷音频可用性未验收；本轮未触发真实出题（author/solver 网关当前不可用）。
- 页面端到端（考试设置读几遍 → 出题 → 教师听力稿 → 提示旁白/语速 → 生成音频 → 试听/下载）未在桌面浏览器实测，按 AGENTS 标“浏览器未验证”。
- Edge-TTS 为微软在线语音服务，音色/可用性随时间与网络变化；音频正确性不由渲染成功证明。
- 旧纯文本听力稿不自动升级、不自动补音频；非听力卷不生成听力音频。

## 失败记录

- `paper-content` 校验首轮因 `listening: None` 失败，改为缺省不写字段。
- 初稿 author 骨架原先对所有题固定写 `listening_script: ""`，结构化 schema 生效后使中文材料题被判 `HERMES_OUTPUT_INVALID`；改为非听力槽不写该字段，并在听力槽提供 `listening_script_example` 结构样例。
- `listening-material` schema 内嵌 `$defs` 导致 `$ref` 指向文档根失败，改为根级 `$defs`。
- 全量离线门禁失败包含既有问题，未删除断言或放宽规则；后续需建立基线并单独处理。
