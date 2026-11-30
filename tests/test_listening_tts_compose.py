import unittest
from pathlib import Path

from services.listening_tts import events as event_rules
from services.listening_tts import narration as narration_rules
from services.listening_tts import options as option_rules
from services.listening_tts.compose import ComposeError, compose_audio


def part(order, script):
    return {"order": order, "slot_id": f"slot_{order}", "script": script}


def script(sections, opening=None, closing=None):
    value = {"schema_version": 1, "sections": sections}
    if opening is not None:
        value["opening"] = opening
    if closing is not None:
        value["closing"] = closing
    return value


def section(order, genre, read_count, items, instruction="听录音，选择最佳选项。"):
    return {"order": order, "genre": genre, "title": f"第{order}节",
            "instruction": {"speaker": "NARRATOR", "text": instruction},
            "read_count": read_count,
            "items": [{"label": label, "turns": turns, "pause_after": pause}
                      for label, turns, pause in items]}


class FakeSynth:
    def __init__(self):
        self.calls = []

    def __call__(self, speaker, text, output):
        self.calls.append((speaker, text))
        Path(output).write_bytes(b"ID3" + b"0" * 3000)


class FakeMedia:
    def __init__(self):
        self.silences, self.music_calls, self.concat_sizes = [], [], []

    def silence(self, seconds, output):
        self.silences.append(round(float(seconds), 2))
        Path(output).write_bytes(b"ID3" + b"0" * 2000)

    def music(self, output, seconds=16):
        self.music_calls.append(seconds)
        Path(output).write_bytes(b"ID3" + b"0" * 2000)

    def concat(self, files, output):
        self.concat_sizes.append(len(files))
        Path(output).write_bytes(b"ID3" + b"1" * 4000)


class ComposeTests(unittest.TestCase):
    def setUp(self):
        self.workdir = Path(self._testMethodName + "-work")

    def test_reading_counts_follow_frozen_config(self):
        sections = [section(1, "sentence", 1, [("Number 1", [{"speaker": "FEMALE", "text": "Hello."}], 5)]),
                    section(2, "dialogue", 2, [("Number 2", [{"speaker": "FEMALE", "text": "Hi."},
                                                             {"speaker": "MALE", "text": "Welcome."}], 4)])]
        synth, media = FakeSynth(), FakeMedia()
        data, report = compose_audio([part(1, script(sections))], options={}, narration={}, meta={},
                                     read_config={"sentence_read_count": 2, "dialogue_read_count": 3},
                                     workdir=self.workdir, synth=synth, media=media)
        texts = [text for _speaker, text in synth.calls]
        self.assertEqual(texts.count("Hello."), 2)
        self.assertEqual(texts.count("Hi."), 3)
        self.assertEqual(texts.count("Number 2"), 3)
        self.assertEqual(report["speech_segments"], len(synth.calls))
        self.assertEqual(len(media.music_calls), 1)
        self.assertTrue(data.startswith(b"ID3"))

    def test_defaults_come_from_genre_when_config_absent(self):
        sections = [section(1, "passage", 2, [("短文", [{"speaker": "FEMALE", "text": "Story."}], 8)])]
        synth, media = FakeSynth(), FakeMedia()
        compose_audio([part(1, script(sections))], options={}, narration={}, meta={}, read_config={},
                      workdir=self.workdir, synth=synth, media=media)
        self.assertEqual([text for _s, text in synth.calls].count("Story."), 2)
        self.assertNotIn("短文", [text for _s, text in synth.calls],
                         "短文题号不应朗读")

    def test_teacher_narration_overrides_script_text(self):
        sections = [section(1, "sentence", 1, [("Number 1", [{"speaker": "FEMALE", "text": "Hello."}], 5)])]
        synth, _media = FakeSynth(), FakeMedia()
        narration = narration_rules.normalize_narration({"sections": {"1": "请听句子，读两遍。"}}, [1])
        compose_audio([part(1, script(sections))], options={}, narration=narration,
                      meta={}, read_config={}, workdir=self.workdir, synth=synth, media=FakeMedia())
        self.assertIn("请听句子，读两遍。", [text for _s, text in synth.calls])
        self.assertNotIn("听录音，选择最佳选项。", [text for _s, text in synth.calls])

    def test_default_opening_renders_title_placeholder(self):
        from services.listening_tts.events import build_events
        sections = [section(1, "sentence", 1, [("Number 1", [{"speaker": "FEMALE", "text": "Hi."}], 5)])]
        events = build_events([part(1, script(sections))], narration={}, meta={"title": "九年级英语B卷"},
                              read_config={}, defaults={"opening": narration_rules.default_opening,
                                                        "closing": narration_rules.default_closing})
        opening = events[:3]
        self.assertEqual([event["kind"] for event in opening], ["speech"] * 3)
        self.assertEqual(opening[0]["text"], "九年级英语B卷")
        self.assertIn("调试音量", opening[1]["text"])
        self.assertIn("听力测试现在开始", opening[2]["text"])
        self.assertEqual(events[3], {"kind": "silence", "seconds": event_rules.LEAD_SILENCE})
        self.assertEqual(events[4]["kind"], "music")
        self.assertEqual(events[-2]["kind"], "speech")
        self.assertIn("听力测试到此结束", events[-2]["text"])

    def test_legacy_string_script_is_refused(self):
        with self.assertRaises(ComposeError):
            compose_audio([{"order": 1, "script": "legacy free text"}], options={}, narration={},
                          meta={}, read_config={}, workdir=self.workdir, synth=FakeSynth(), media=FakeMedia())

    def test_short_output_is_refused(self):
        class ShortMedia(FakeMedia):
            def concat(self, files, output):
                Path(output).write_bytes(b"x")
        with self.assertRaises(ComposeError):
            compose_audio([part(1, script([section(1, "sentence", 1,
                [("Number 1", [{"speaker": "FEMALE", "text": "Hi."}], 5)])]))],
                options={}, narration={}, meta={}, read_config={}, workdir=self.workdir,
                synth=FakeSynth(), media=ShortMedia())


class OptionAndNarrationRuleTests(unittest.TestCase):
    def test_option_allowlists(self):
        options = option_rules.normalize_options({"rate_profile": "slow", "voices": {"MALE": "en-GB-RyanNeural"}})
        self.assertEqual(options["rate_profile"], "slow")
        self.assertEqual(option_rules.voice_for(options, "MALE"), "en-GB-RyanNeural")
        self.assertEqual(option_rules.rate_for(options, "FEMALE"), "-15%")
        for bad in ({"rate_profile": "warp"}, {"voices": {"CHILD": "x"}},
                    {"voices": {"NARRATOR": "en-US-JennyNeural"}}, {"unknown": 1}):
            with self.assertRaises(option_rules.InvalidOptions):
                option_rules.normalize_options(bad)

    def test_narration_validation(self):
        value = narration_rules.normalize_narration(
            {"opening": "开始。", "sections": {"1": "第一节提示。"}, "closing": [{"speaker": "NARRATOR", "text": "结束。"}]},
            [1, 2])
        self.assertEqual(value["opening"][0]["text"], "开始。")
        self.assertEqual(value["sections"]["1"][0]["text"], "第一节提示。")
        for bad in ({"sections": {"3": "x"}}, {"unknown": "x"}, {"opening": ""},
                    {"closing": [{"speaker": "CHILD", "text": "x"}]}):
            with self.assertRaises(narration_rules.InvalidNarration):
                narration_rules.normalize_narration(bad, [1, 2])


if __name__ == "__main__":
    unittest.main()
