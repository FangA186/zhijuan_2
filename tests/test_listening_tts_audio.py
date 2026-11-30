import tempfile
import unittest
from pathlib import Path

from services.listening_tts import audio, storage
from services.listening_tts.admission import _section_orders, reading_configs
from services.listening_tts.assembly import collect_parts
from services.listening_tts.identity import options_identity, request_hash


def _ffmpeg_available():
    try:
        audio.ffmpeg_binary()
        return True
    except Exception:
        return False


class StorageTests(unittest.TestCase):
    def test_roundtrip_and_key_guard(self):
        with tempfile.TemporaryDirectory() as root:
            storage.save("abc123.mp3", b"ID3" + b"0" * 2000, root=root)
            self.assertEqual(storage.read("abc123.mp3", root=root)[:3], b"ID3")
            for bad in ("../escape.mp3", "/abs.mp3", "abc.wav", ""):
                with self.assertRaises(storage.AudioStorageError):
                    storage.read(bad, root=root)

    def test_size_guard(self):
        with self.assertRaises(storage.AudioStorageError):
            storage.save("x.mp3", b"", root=tempfile.gettempdir())


@unittest.skipUnless(_ffmpeg_available(), "本机未安装 ffmpeg，音频工具测试跳过")
class AudioToolTests(unittest.TestCase):
    def test_silence_music_and_concat_produce_mp3(self):
        with tempfile.TemporaryDirectory() as workdir:
            directory = Path(workdir)
            one, two, music, joined = (str(directory / name) for name in
                                       ("a.mp3", "b.mp3", "music.mp3", "joined.mp3"))
            audio.silence(1.0, one)
            audio.silence(2.5, two)
            audio.music(music, 10)
            audio.concat([one, two, music], joined)
            for path in (one, two, music, joined):
                self.assertGreater(Path(path).stat().st_size, 4096, path)
                self.assertTrue(Path(path).read_bytes().startswith(b"ID3"), path)
            self.assertGreater(Path(joined).stat().st_size, Path(one).stat().st_size)


class AssemblyRuleTests(unittest.TestCase):
    def test_reading_configs_use_defaults_for_missing_or_bad_values(self):
        spec = {"listening_config": {"sentence_read_count": 3, "dialogue_read_count": 0,
                                     "passage_read_count": "two"}}
        config = reading_configs(spec)
        self.assertEqual(config["sentence_read_count"], 3)
        self.assertEqual(config["dialogue_read_count"], 2)
        self.assertEqual(config["passage_read_count"], 2)

    def test_section_orders_and_collect_parts_order_by_slot(self):
        script_a = {"schema_version": 1, "sections": [{"order": 2, "genre": "sentence",
            "instruction": {"speaker": "NARRATOR", "text": "x"}, "read_count": 1,
            "items": [{"label": "Number 1", "turns": [{"speaker": "FEMALE", "text": "Hi."}]}]}]}
        rows = [{"slot_id": "s2", "candidate": {"private": {"listening_script": script_a}}},
                {"slot_id": "s1", "candidate": {"private": {"listening_script": script_a}}}]
        slots = {"s1": {"slot_id": "s1", "order": 1, "source_kind": "listening_choice"},
                 "s2": {"slot_id": "s2", "order": 2, "source_kind": "listening_dialogue"},
                 "s3": {"slot_id": "s3", "order": 3, "kind": "short_answer"}}
        parts = collect_parts(rows, slots)
        self.assertEqual([part["slot_id"] for part in parts], ["s1", "s2"])
        self.assertEqual(_section_orders(parts), [2])

    def test_identity_is_stable_and_option_sensitive(self):
        self.assertEqual(options_identity({}), options_identity(None))
        self.assertNotEqual(options_identity({"rate_profile": "slow"}),
                            options_identity({"rate_profile": "fast"}))
        base = {"session_id": "s", "generation_job_id": "j", "options": {}, "narration": {}}
        self.assertEqual(request_hash(**base), request_hash(**base))
        self.assertNotEqual(request_hash(**base),
                            request_hash(**{**base, "narration": {"sections": {"1": "x"}}}))


if __name__ == "__main__":
    unittest.main()
