"""Default pre-exam sound check and 3-turn trial conversation matching the teacher Edge-TTS script."""
from __future__ import annotations

from .narration import render_placeholders

DEFAULT_TRIAL_CONVERSATION = (
    ("FEMALE", "Sound check. Hello, boys and girls. Welcome to the English listening test. Please check that you can hear the recording clearly.", 1.5),
    ("NARRATOR", "下面是一段试听对话，请仔细听。", 1.2),
    ("FEMALE", "Hello, Mike. What are you doing here?", 0.8),
    ("MALE", "Hi, Amy. I'm looking for a book about traditional festivals in the library.", 1.0),
    ("FEMALE", "That sounds interesting. Do you have any plans for the coming weekend?", 0.8),
    ("MALE", "Yes. I'm going to the park with my family. We will fly kites there.", 1.0),
    ("FEMALE", "Sounds great! The weather will be sunny and warm.", 0.8),
    ("MALE", "Yes. I hope you will have a wonderful weekend, too.", 2.5),
    ("NARRATOR", "试音到此结束。{title}，听力测试现在开始。请同学们认真听录音，按要求答题。", 4.0),
)


def default_trial_opening(meta):
    meta = dict(meta or {})
    title = str(meta.get("title") or "").strip() or str(meta.get("exam_name") or "").strip() or "英语听力测试"
    meta["title"] = title
    return [
        {"speaker": "NARRATOR", "text": f"{title}，试听阶段。", "pause_after": 1.0},
        {"speaker": "NARRATOR", "text": "请听下面一段音乐，并调试音量。", "pause_after": 0.8},
    ]


def default_trial_conversation(meta):
    meta = dict(meta or {})
    title = str(meta.get("title") or "").strip() or str(meta.get("exam_name") or "").strip() or "英语"
    meta["title"] = title
    return [
        {"speaker": speaker, "text": render_placeholders(text, meta), "pause_after": pause}
        for speaker, text, pause in DEFAULT_TRIAL_CONVERSATION
    ]
