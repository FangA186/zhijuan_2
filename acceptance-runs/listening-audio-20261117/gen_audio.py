"""Synthetic teacher listening audio: real Edge-TTS segments + local ffmpeg (no model)."""
import json, sys, tempfile, subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from services.listening_tts.audio import ffmpeg_binary, LocalMedia
from services.listening_tts.compose import compose_audio
from services.listening_tts.narration import normalize_narration
from services.listening_tts.options import normalize_options, identity
from services.listening_tts.synth import synthesize

SCRIPT = {
    "schema_version": 1,
    "opening": [{"speaker": "NARRATOR", "text": "合成样例卷，听力测试。", "pause_after": 1.5}],
    "sections": [
        {"order": 1, "genre": "sentence", "title": "第一节",
         "instruction": {"speaker": "NARRATOR", "text": "听句子，选择与句子意思一致的图画。每个句子读一遍。"},
         "read_count": 1,
         "items": [{"label": "Number 1", "pause_after": 5,
                   "turns": [{"speaker": "FEMALE", "text": "My grandfather enjoys drinking tea every afternoon."}]},
                  {"label": "Number 2", "pause_after": 5,
                   "turns": [{"speaker": "MALE", "text": "Our class collected plastic bottles along the beach."}]}]},
        {"order": 2, "genre": "dialogue", "title": "第二节",
         "instruction": {"speaker": "NARRATOR", "text": "听对话，选择最佳选项。对话读两遍。"},
         "read_count": 2,
         "items": [{"label": "Number 3", "pause_after": 4,
                   "turns": [{"speaker": "FEMALE", "text": "How much are the crayons?"},
                             {"speaker": "MALE", "text": "They are six yuan."}]}]},
    ],
    "closing": [{"speaker": "NARRATOR", "text": "听力测试到此结束。", "pause_after": 2}],
}

class RealSynth:
    def __call__(self, speaker, text, output):
        return synthesize(speaker, text, output, options={"rate_profile": "normal"})

def main():
    out = Path(__file__).resolve().parent / "synthetic-listening.mp3"
    with tempfile.TemporaryDirectory() as workdir:
        data, report = compose_audio(
            [{"order": 1, "slot_id": "synthetic", "script": SCRIPT}],
            options=normalize_options({"rate_profile": "normal"}),
            narration=normalize_narration({}, [1, 2]),
            meta={"title": "合成样例卷"}, read_config={"sentence_read_count": 1, "dialogue_read_count": 2},
            workdir=workdir, synth=RealSynth(), media=LocalMedia())
    out.write_bytes(data)
    probe = subprocess.run([ffmpeg_binary(), "-hide_banner", "-i", str(out), "-f", "null", "-"],
                           capture_output=True, text=True)
    line = next((row for row in probe.stderr.splitlines() if row.strip().startswith("Duration")), "?")
    print(json.dumps({"bytes": len(data), "duration": line.strip(), "report": report}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
