import unittest
from unittest.mock import patch

from services.listening_tts.admission import _section_orders, reading_configs
from services.listening_tts.assembly import AudioAdmissionError, parts_for_job


def script():
    return {"schema_version": 1, "opening": [{"speaker": "NARRATOR", "text": "调试音量。"}],
            "sections": [{"order": 1, "genre": "dialogue",
                          "instruction": {"speaker": "NARRATOR", "text": "对话读两遍。"},
                          "read_count": 2,
                          "items": [{"label": "Number 1", "turns": [
                              {"speaker": "FEMALE", "text": "Hi."},
                              {"speaker": "MALE", "text": "Hello."}]}]}],
            "closing": [{"speaker": "NARRATOR", "text": "结束。"}]}


class _Conn:
    def __enter__(self): return self
    def __exit__(self, *args): return False


class FakeDrafts:
    document = {}

    def __init__(self, jobs=None):
        self.psycopg = type("PS", (), {"connect": lambda _dsn: _Conn()})
        self.dsn = None

    def _content(self, conn, sid, revision):
        return self.document


class AdmissionRuleTests(unittest.TestCase):
    def test_reading_configs_fall_back_to_defaults(self):
        self.assertEqual(reading_configs({}), {"sentence_read_count": 1, "dialogue_read_count": 2,
                                              "passage_read_count": 2})
        self.assertEqual(reading_configs({"listening_config": {"sentence_read_count": 3,
                                                               "dialogue_read_count": 0,
                                                               "passage_read_count": 9}}),
                         {"sentence_read_count": 3, "dialogue_read_count": 2, "passage_read_count": 2})

    def test_draft_parts_read_the_structured_script_from_the_content_revision(self):
        job = {"job_id": "j1", "job_kind": "draft_generation", "session_id": "s1",
               "result": {"content_revision": 3}, "input": {"spec": {"title": "英语卷"}}}
        FakeDrafts.document = {"listening": script()}
        with patch("services.draft_first.repository.DraftRepository", FakeDrafts):
            parts, spec = parts_for_job(None, "s1", {"state": {}}, job)
        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0]["slot_id"], "draft_listening")
        self.assertEqual(spec["title"], "英语卷")
        self.assertEqual(_section_orders(parts), [1])

    def test_draft_paper_without_listening_script_is_refused(self):
        job = {"job_id": "j1", "job_kind": "draft_generation", "session_id": "s1",
               "result": {"content_revision": 2}, "input": {"spec": {}}}
        FakeDrafts.document = {"nodes": []}
        with patch("services.draft_first.repository.DraftRepository", FakeDrafts):
            with self.assertRaises(AudioAdmissionError):
                parts_for_job(None, "s1", {"state": {}}, job)

    def test_legacy_generation_uses_listening_slots_only(self):
        class Jobs:
            def results(self, job_id):
                return [{"slot_id": "s1", "candidate": {"private": {"listening_script": script()}}},
                        {"slot_id": "s2", "candidate": {"private": {}}}]

        job = {"job_id": "j2", "slots": [
            {"slot_id": "s1", "order": 1, "source_kind": "listening_choice"},
            {"slot_id": "s2", "order": 2, "kind": "short_answer"}]}
        parts, _spec = parts_for_job(Jobs(), "s1", {"state": {"workflow": {"file_job_id": "j2"}}}, job)
        self.assertEqual([part["slot_id"] for part in parts], ["s1"])

    def test_generation_from_another_session_is_refused(self):
        job = {"job_id": "j2", "workbench_session_id": "other", "slots": []}
        with self.assertRaises(AudioAdmissionError):
            parts_for_job(None, "s1", {"state": {}}, job)


if __name__ == "__main__":
    unittest.main()
