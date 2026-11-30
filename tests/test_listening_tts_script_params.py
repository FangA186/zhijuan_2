"""Offline tests for parameterized Edge-TTS script flow (trial dialog, rates, per-item repeats & text edits)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.listening_tts import narration as narration_rules
from services.listening_tts import options as option_rules
from services.listening_tts.compose import compose_audio
from services.listening_tts.synth import EdgeSynth


class _RecordingSynth:
    def __init__(self, options):
        self.options = options
        self.calls = []

    def __call__(self, speaker, text, output, *, rate_override=None, genre=None):
        rate = rate_override or option_rules.rate_for(self.options, speaker, genre=genre)
        self.calls.append((speaker, rate, text))
        Path(output).write_bytes(b"ID3" + b"0" * 2400)


class _FakeMedia:
    def __init__(self):
        self.music_calls = []
        self.silences = []

    def silence(self, seconds, output):
        self.silences.append(round(float(seconds), 2))
        Path(output).write_bytes(b"ID3" + b"0" * 1600)

    def music(self, output, seconds=16):
        self.music_calls.append(seconds)
        Path(output).write_bytes(b"ID3" + b"0" * 1600)

    def concat(self, files, output):
        Path(output).write_bytes(b"ID3" + b"1" * 4000)


class ListeningScriptParamsTests(unittest.TestCase):
    def test_slow_clear_preset_and_custom_rates(self):
        opts = option_rules.normalize_options({
            "rate_profile": "slow_clear",
            "include_trial_dialog": True,
            "item_first_repeat": True,
        })
        self.assertEqual(option_rules.rate_for(opts, "NARRATOR"), "-12%")
        self.assertEqual(option_rules.rate_for(opts, "FEMALE"), "-20%")
        self.assertEqual(option_rules.rate_for(opts, "MALE"), "-20%")
        self.assertEqual(option_rules.rate_for(opts, "FEMALE", genre="passage"), "-23%")

        custom = option_rules.normalize_options({
            "rate_profile": "slow_clear",
            "rates": {"FEMALE": "-25%", "PASSAGE": "-28%"},
        })
        self.assertEqual(option_rules.rate_for(custom, "FEMALE"), "-25%")
        self.assertEqual(option_rules.rate_for(custom, "FEMALE", genre="passage"), "-28%")
        self.assertEqual(option_rules.rate_for(custom, "NARRATOR"), "-12%")
        for bad in ({"rates": {"FEMALE": "-80%"}}, {"rates": {"FEMALE": "fast"}}, {"rates": {"BAD": "-10%"}}):
            with self.assertRaises(option_rules.InvalidOptions):
                option_rules.normalize_options(bad)

    def test_edge_synth_forwards_options_and_genre(self):
        opts = option_rules.normalize_options({"rate_profile": "slow_clear"})
        with patch("services.listening_tts.synth.synthesize") as mock_synth:
            EdgeSynth(options=opts)("FEMALE", "Story.", "/tmp/out.mp3", genre="passage")
        mock_synth.assert_called_once_with(
            "FEMALE", "Story.", "/tmp/out.mp3",
            options=opts, cache_dir=None, rate_override=None, genre="passage",
        )

    def test_trial_dialog_item_first_repeats_and_text_overrides(self):
        parts = [{"order": 1, "slot_id": "draft_listening", "script": {
            "schema_version": 1,
            "sections": [
                {
                    "order": 1, "genre": "sentence", "title": "第一节 听单词",
                    "instruction": {"speaker": "NARRATOR", "text": "第一节，听录音。"},
                    "read_count": 2,
                    "items": [
                        {"label": "Number 1", "turns": [{"speaker": "FEMALE", "text": "Visited."}], "pause_after": 5.0},
                        {"label": "Number 2", "turns": [{"speaker": "MALE", "text": "Festival."}], "pause_after": 5.0},
                    ],
                },
                {
                    "order": 2, "genre": "passage", "title": "第二节 听短文",
                    "instruction": {"speaker": "NARRATOR", "text": "第二节，听短文。"},
                    "read_count": 2,
                    "items": [{"label": "短文", "turns": [{"speaker": "FEMALE", "text": "Original passage."}], "pause_after": 12.0}],
                },
            ],
        }}]
        opts = option_rules.normalize_options({
            "rate_profile": "slow_clear",
            "rates": {"FEMALE": "-22%", "PASSAGE": "-25%"},
            "include_trial_dialog": True,
            "item_first_repeat": True,
        })
        narration = narration_rules.normalize_narration({
            "read_counts": {"1": 3, "2": 2},
            "item_texts": {
                "1": [{"turns": [{"speaker": "FEMALE", "text": "Visited."}]}, {"read_count": 2, "turns": [{"speaker": "MALE", "text": "Dragon."}]}],
                "2": [{"turns": [{"speaker": "FEMALE", "text": "Edited passage."}]}],
            },
        }, [1, 2])
        synth, media = _RecordingSynth(opts), _FakeMedia()
        with tempfile.TemporaryDirectory() as workdir:
            data, report = compose_audio(
                parts, options=opts, narration=narration,
                meta={"title": "六年级英语诊断卷"}, read_config={},
                workdir=workdir, synth=synth, media=media,
            )
        self.assertTrue(data.startswith(b"ID3"))
        self.assertEqual(media.music_calls, [16.0])
        texts = [t for _s, _r, t in synth.calls]
        self.assertTrue(any("试听阶段" in t for t in texts))
        self.assertTrue(any("Sound check." in t for t in texts))
        self.assertTrue(any("试音到此结束。六年级英语诊断卷" in t for t in texts))
        # Item 1 reads 3 times consecutively: first with Number 1., then twice without
        idx1 = texts.index("Number 1. Visited.")
        self.assertEqual(texts[idx1:idx1 + 3], ["Number 1. Visited.", "Visited.", "Visited."])
        # Item 2 overridden to read_count=2 and text="Dragon."
        idx2 = texts.index("Number 2. Dragon.")
        self.assertEqual(texts[idx2:idx2 + 2], ["Number 2. Dragon.", "Dragon."])
        self.assertNotIn("Festival.", texts)
        # Passage uses edited text and -25% rate
        passage_calls = [(r, t) for _s, r, t in synth.calls if t == "Edited passage."]
        self.assertEqual(passage_calls, [("-25%", "Edited passage."), ("-25%", "Edited passage.")])
        self.assertGreater(report["speech_segments"], 15)


if __name__ == "__main__":
    unittest.main()
