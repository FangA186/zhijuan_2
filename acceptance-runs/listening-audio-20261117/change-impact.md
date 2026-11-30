# 变更影响记录：英语听力结构化朗读稿与教师听力音频

任务 ID / 功能 ID：DEV-30（新增，经 2026-11-17 计划批准）
实际分支、HEAD、未提交修改：main / 5dca92db；工作区含大量既有未提交改动，本次只登记听力相关路径
本次要改变的用户行为：英语听力稿从自由文本变为结构化（男声/女声/旁白、读几遍、停顿、提示旁白）；考试设置提供读几遍；定稿页可编辑提示旁白/语速并生成、试听、下载教师听力 MP3
本次明确不改变的行为：学生卷公开题面不出现朗读稿或音频；分值/题型/题数/审批与发布规则不变；非听力卷流程不变；旧纯文本稿不自动改写

## 实际影响
- 直接修改的模块与文件：
  - 契约：`contracts/listening-script-v1.schema.json`、`candidate.schema.json`、`listening-material-v1.schema.json`、`paper-content-v1.schema.json`、`draft-generation-v1.schema.json`、`exam-spec.schema.json`
  - 生成：`services/exam/listening_policy.py`、`listening_material.py`、`generation_context.py`、`question_generation.py`、`question_review.py`、`student_generation.py`、`student_generation_input.py`、`spec_validation.py`；`services/draft_first/listening_script.py`、`input.py`、`worker.py`、`artifact_worker.py`；`services/material_understanding/draft_input.py`
  - 合成与接口：`services/listening_tts/`（新增）、`services/api/routes/workbench_listening_audio_routes.py`（新增）、`workbench_routes.py`、`services/workbench/snapshot.py`、`services/worker/workbench_dispatch.py`、`requirements-runtime.lock`
  - 技能：`skills/listening-material-author/SKILL.md`、`skills/draft-author/SKILL.md`；`services/agent_runtime/dsh/prompt.py`
  - 前端：`ListeningAudioPanel.tsx`（新增）、`PaperSetupOptions.tsx`、`finalizeState.ts`、`FinalizeDownloads.tsx`、`FinalizeWorkspace.tsx`、`DraftArtifactPanel.tsx`、`usePaperSetup.ts`、`types/draftPaper.ts`、`types/spec.ts`、`types/conversation.ts`、`lib/apiDraftPaper.ts`、`lib/apiBase.ts`
- 调用方、共享 schema、依赖和依赖方：draft-generation schema 被 dsh 提示词直接注入；candidate 校验用于旧考试链路；paper-content 校验用于全部初稿写库；新增 `edge-tts`/`imageio-ffmpeg` 依赖与联网语音调用（仅教师显式触发）
- 新增/删除/重命名路径，脚本未映射内容：新增 `services/listening_tts/`、`workbench_listening_audio_routes.py`、`ListeningAudioPanel.tsx`、`contracts/listening-script-v1.schema.json`、`acceptance-runs/listening-audio-20261117/`
- 数据迁移、兼容、模型/Skill/工具权限、成本影响：无 DDL；旧纯文本稿只读兼容；不新增模型工具/网络权限；音频合成不是模型计费调用
- 应保持的回归行为及编号：`FEAT-DOCX`/`FEAT-EXPORT`/`FEAT-BLIND`/`FEAT-CHECK` 与教师稿既有导出；既有 `listening_script` 泄漏检查与盲解注入文本

## 验证计划与执行结果
| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 结构化契约与旧考试链路 | 读写兼容、检漏与盲解 | `.venv/bin/python -m pytest tests/test_listening_structured_script.py tests/test_listening_solver_projection.py tests/test_generated_paper_render.py` | PASS（31） | 本报告 tests.log 同目录 |
| TTS 事件与音频工具 | 读遍数/旁白/拼接 | `.venv/bin/python -m pytest tests/test_listening_tts_compose.py tests/test_listening_tts_audio.py tests/test_listening_tts_admission.py` | PASS（19） | 同上 |
| 初稿结构化听力 | 草稿生成、渲染与拒绝 | `.venv/bin/python -m pytest tests/test_draft_listening_script.py` | PASS（5） | 同上 |
| 初稿相关回归 | 防止草稿流程回退 | `.venv/bin/python -m pytest tests/test_draft_*.py tests/test_listening_*.py tests/test_material_understanding*.py` | 228 通过 / 1 既有失败 | 同上；失败为 `test_draft_exact_fonts.py` 既有用例 |
| 前端定稿分组 | 听力稿 Word/PDF 入口 | `node --test tests/frontend_finalize_listening.test.mjs` | PASS（3） | 本目录 |
| 前端构建 | 类型与打包 | `cd apps/web && npm run build` | PASS | 本目录 build.log（待补） |
| 200 行门禁 | 可维护性 | `.venv/bin/python tools/check_code_lines.py` | PASS（0 超限） | 同上 |
| 真实音频样例 | 证明合成链路可用 | `.venv/bin/python acceptance-runs/listening-audio-20261117/gen_audio.py` | PASS（1:23 MP3） | `synthetic-listening.mp3` |
| 全量离线套件 | 基线核对 | `tools/offline_gate.sh` | FAIL（52/189 既有失败） | `offline-report.json`、`tests.log` |
| 桌面浏览器冒烟 | 产物可加载 | `browser_smoke.py`（Playwright 1440×1000） | PASS（pageerror 0 / 失败请求 0） | `browser_smoke.py`、`browser-landing.png` |

## 决策与恢复
批准变更记录：`docs/decisions/2026-11-17-listening-script-and-audio.md`
失败后的恢复步骤/不可逆影响：合成失败保留缓存段可重试，不发布半成品；未知任务不自动重发；删除 `.runtime/listening-audio` 可清理已登记音频，需同时清理会话文件记录
尚未确认的风险和下一动作：真实模型结构化听力质量、桌面浏览器端到端、全量离线基线失败归类；下一步真实出题后核验并补浏览器验收
