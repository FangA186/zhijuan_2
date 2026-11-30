import unittest

from tests.draft_fixture import paper_document
from services.draft_first.listening_script import (ListeningScriptError, listening_docx,
    listening_required, validate_listening)
from services.draft_first.validation import validate_paper


def listening_script():
    return {
        "schema_version": 1,
        "opening": [{"speaker": "NARRATOR", "text": "请听音乐并调试音量。", "pause_after": 1.5}],
        "sections": [{
            "order": 1, "genre": "dialogue", "title": "第一节",
            "instruction": {"speaker": "NARRATOR", "text": "听对话，选择最佳选项。对话读两遍。"},
            "read_count": 2,
            "items": [{"label": "Number 1", "turns": [
                {"speaker": "FEMALE", "text": "Good morning."},
                {"speaker": "MALE", "text": "Good morning. How can I help you?"}], "pause_after": 5}],
        }],
        "closing": [{"speaker": "NARRATOR", "text": "听力测试到此结束。", "pause_after": 2}],
    }


def listening_structure():
    return {"sections": [{"title": "一、听力", "questions": []}]}


class ListeningRequirementTests(unittest.TestCase):
    def test_structure_with_listening_section_requires_script(self):
        self.assertTrue(listening_required(listening_structure()))
        self.assertFalse(listening_required({"sections": [{"title": "二、阅读", "questions": []}]}))
        self.assertTrue(listening_required({"sections": [{"title": "一、选择", "questions": [
            {"source_kind": "listening_choice"}]}]}))

    def test_missing_script_for_listening_paper_fails(self):
        with self.assertRaisesRegex(ListeningScriptError, "朗读稿"):
            validate_listening(None, required=True)
        self.assertIsNone(validate_listening(None, required=False))

    def test_structured_script_is_validated_and_private_text_is_rejected(self):
        script = listening_script()
        self.assertEqual(validate_listening(script, required=True), script)
        script["sections"][0]["items"][0]["turns"][0]["text"] = "参考答案：A"
        with self.assertRaisesRegex(ListeningScriptError, "答案"):
            validate_listening(script, required=True)
        for broken in ({"schema_version": 2, "sections": []},
                       {"schema_version": 1, "sections": [{"order": 1}]},
                       "legacy free text"):
            with self.assertRaises(ListeningScriptError):
                validate_listening(broken, required=True)

    def test_paper_content_carries_the_script(self):
        document = {**paper_document(), "listening": listening_script()}
        validate_paper(document)
        broken = {**paper_document(), "listening": {"schema_version": 1, "sections": "nope"}}
        with self.assertRaises(Exception):
            validate_paper(broken)


class ListeningDocxTests(unittest.TestCase):
    def test_teacher_docx_labels_speakers_and_read_counts(self):
        content = {**paper_document(), "title": "五年级英语听力卷"}
        spec = {"listening_config": {"dialogue_read_count": 2}}
        document = listening_docx(content, spec, listening_script())
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        joined = "\n".join(paragraphs)
        self.assertIn("教师听力稿", joined)
        self.assertIn("读2遍", joined)
        self.assertIn("〔女声〕Good morning.", joined)
        self.assertIn("〔男声〕Good morning. How can I help you?", joined)
        self.assertIn("听力测试到此结束。", joined)
        self.assertNotIn("PRIVATE", joined)


if __name__ == "__main__":
    unittest.main()
