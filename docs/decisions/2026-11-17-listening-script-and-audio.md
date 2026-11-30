# 英语听力结构化朗读稿与教师听力音频（Edge-TTS）

状态：ACCEPTED，依据 2026-11-17 用户批准的计划（结构化听力稿 + 页面可设置读几遍/语速/提示旁白 + Edge-TTS 合成 MP3 一并实施）。本记录不构成听力质量、音频正确性或生产安全签收。

## 背景

此前英语听力只保存自由文本 `listening_script` / `teacher_listening_material.script`，没有说话人（男声/女声/旁白）、朗读遍数、停顿与卷头提示旁白的结构，无法稳定转成可播放音频，也无法在页面按题型设置朗读参数。参考实现为外部仓库的 `Exam_B_Revision_TTS.py`（Edge-TTS + ffmpeg，44.1kHz mono 192k MP3，按段缓存）。

## 决定

1. 新增结构化契约 `contracts/listening-script-v1.schema.json`：`schema_version=1`、`opening[]`、`sections[]`（`order`、`genre ∈ {sentence,dialogue,passage}`、`title`、`instruction` 旁白、`read_count 1..3`、`items[]`）、`closing[]`；turn 含 `speaker ∈ {NARRATOR,FEMALE,MALE}`、`text`、可选 `pause_after`。
   - `candidate.private.listening_script`、`listening-material-v1.script`、`paper-content-v1.listening`、`draft-generation-v1.listening` 复用同一结构；candidate 内联 `$defs` 由测试保证与独立契约一致。
2. 参数分层：
   - **读几遍**（内容性，冻结）：canonical `listening_config`（句子/对话/短文 1..3，缺省 1/2/2）。初稿流程写入 `draft_first` spec，随规格版本失效；旧考试流程写入 `exam-spec.schema.json`。
   - **语速、音色、提示旁白文案**（渲染期，不冻结）：只在合成听力音频时提交；不触发模型、不改 `spec_revision`。
3. 教师音频由新增 `services/listening_tts/` 生成：`compose` 展开事件（opening → 试音音乐 → 各节 instruction → read_count 次 items → closing），`synth` 调 Edge-TTS 并按 sha256(voice|rate|text) 段落缓存，`audio` 负责静音/音乐/拼接，全部成功后才登记 `teacher_listening` MP3。新增依赖 `edge-tts==7.3.1`、`imageio-ffmpeg==0.8.1`（系统 ffmpeg 兜底）。
4. 合成走独立异步任务 `listening_audio`（`generation_jobs` + outbox + worker），按会话单飞；失败或未知不发布半成品、不自动重触发。音频仅教师可见（`audience=teacher_listening`，`media_type=audio/mpeg`），下载路由新增 mp3 分支。
5. 教师听力稿 DOCX/PDF 升级为结构化渲染（旁白/男声/女声 + 读 N 遍），并加入定稿文件组（仅当内容含 `listening`）。

## 影响与边界

- 旧纯文本听力稿只读兼容（`listening_script_text` 透传）；音频合成明确拒绝旧纯文本，要求重新生成结构化稿。
- Edge-TTS 是微软在线语音服务，只在教师显式点击时联网；服务可用性、音色一致性与数学/教学正确性未由渲染成功证明。
- 学生卷、公开投影、盲解公开面均不出现朗读稿或音频；`listening` 只存于教师侧内容文档。
- 真实模型生成结构化听力稿的成功率、图/文一致性、整卷音频可用性需在真实出题后另验。
