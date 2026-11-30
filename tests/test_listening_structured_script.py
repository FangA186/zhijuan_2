import copy
import json
import unittest
from pathlib import Path

import jsonschema

from services.agent_runtime.validation.schema_validator import load_schema, validate_candidate
from services.exam.listening_policy import (digest, is_structured_script, listening_script_size,
    listening_script_text, listening_script_transcript, script_leaked_in_public, section_read_count)

ROOT = Path(__file__).resolve().parents[1]


def structured_script(read_count=2):
    return {
        "schema_version": 1,
        "opening": [{"speaker": "NARRATOR", "text": "请听下面一段音乐，并调试音量。", "pause_after": 1.5}],
        "sections": [{
            "order": 1, "genre": "dialogue", "title": "第一节",
            "instruction": {"speaker": "NARRATOR", "text": "听对话，选择最佳选项。对话读两遍。"},
            "read_count": read_count,
            "items": [{
                "label": "Number 1",
                "turns": [{"speaker": "FEMALE", "text": "Good morning."},
                          {"speaker": "MALE", "text": "Good morning. How can I help you?"}],
                "pause_after": 5,
            }],
        }],
        "closing": [{"speaker": "NARRATOR", "text": "听力测试到此结束。", "pause_after": 2}],
    }


def candidate(script):
    return {"public": {"local_id": "q01", "kind": "single_choice", "prompt": [{"type": "text", "text": "听后选择"}],
                       "options": [{"id": "a", "content": [{"type": "text", "text": "甲"}]},
                                   {"id": "b", "content": [{"type": "text", "text": "乙"}]}],
                       "score_x100": 100, "material_ids": [], "children": [], "answer_space_lines": 0},
            "private": {"answers": [{"local_question_id": "q01", "answer_kind": "selection",
                                      "correct_option_ids": ["a"], "accepted_answers": [{"value": "A", "format": "text", "conditions": "唯一正确选项"}],
                                      "solution": [{"type": "text", "text": "听录音可知选 A。"}],
                                      "rubric": [{"id": "rub_01", "description": "听出关键信息", "score_x100": 100, "acceptable_variants": []}]}],
                        "listening_script": script}}


class ListeningContractTests(unittest.TestCase):
    def setUp(self):
        self.schema = load_schema("listening-script-v1.schema.json")

    def test_structured_script_matches_contract(self):
        jsonschema.validate(structured_script(), self.schema)
        jsonschema.validate({"schema_version": 1, "sections": [{
            "order": 2, "genre": "sentence", "instruction": {"speaker": "NARRATOR", "text": "读一遍。"},
            "read_count": 1, "items": [{"label": "Number 6", "turns": [{"speaker": "FEMALE", "text": "Hi."}]}]}]},
            self.schema)

    def test_contract_rejects_unknown_speaker_and_bad_read_count(self):
        for mutate in (
            lambda value: value["sections"][0]["items"][0]["turns"][0].update(speaker="CHILD"),
            lambda value: value["sections"][0].update(read_count=0),
            lambda value: value["sections"][0].update(read_count=4),
            lambda value: value["sections"][0]["instruction"].pop("text"),
            lambda value: value["opening"][0].update(pause_after=-1),
            lambda value: value.update(extra_field=True),
        ):
            broken = structured_script()
            mutate(broken)
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(broken, self.schema)

    def test_candidate_accepts_structured_and_rejects_legacy_string(self):
        validate_candidate(candidate(structured_script()))
        with self.assertRaises(ValueError):
            validate_candidate(candidate("legacy free text script"))

    def test_teacher_material_contract_requires_structured_script(self):
        material = load_schema("listening-material-v1.schema.json")
        jsonschema.validate({"script": structured_script()}, material)
        for value in ({"script": "legacy text"}, {"script": structured_script(), "audio": "x"}):
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(value, material)

    def test_candidate_definition_stays_in_sync_with_shared_contract(self):
        shared = {key: value for key, value in self.schema.items()
                  if key not in {"$schema", "title", "description"}}
        candidate_defs = load_schema("candidate.schema.json")["$defs"]
        inline = {name: candidate_defs[name] for name in ("Turn", "Item", "Section")}
        inline["ListeningScript"] = candidate_defs["ListeningScript"]
        material = load_schema("listening-material-v1.schema.json")
        self.assertEqual(material["$defs"], shared["$defs"])
        self.assertEqual(material["properties"]["script"], {k: v for k, v in shared.items() if k != "$defs"})
        self.assertEqual(inline["Turn"], shared["$defs"]["Turn"])
        self.assertEqual(inline["Item"], shared["$defs"]["Item"])
        self.assertEqual(inline["Section"], shared["$defs"]["Section"])
        self.assertEqual(inline["ListeningScript"], {key: value for key, value in shared.items() if key != "$defs"})


class ListeningPolicyTests(unittest.TestCase):
    def test_flatten_keeps_reading_order(self):
        text = listening_script_text(structured_script())
        self.assertLess(text.index("请听下面一段音乐"), text.index("听对话"))
        self.assertLess(text.index("Good morning."), text.index("听力测试到此结束"))
        self.assertEqual(listening_script_text("legacy text"), "legacy text")
        self.assertEqual(listening_script_text(None), "")

    def test_transcript_labels_speakers_for_review(self):
        transcript = listening_script_transcript(structured_script())
        self.assertIn("旁白：听对话", transcript)
        self.assertIn("女声：Good morning.", transcript)
        self.assertIn("男声：Good morning.", transcript)
        self.assertIn("【第一节】", transcript)
        self.assertIn("Number 1", transcript)

    def test_size_and_identity(self):
        self.assertEqual(is_structured_script(structured_script()), True)
        self.assertGreater(listening_script_size(structured_script()), 20)
        self.assertEqual(digest(structured_script(), {"sentence_read_count": 1}),
                         digest(copy.deepcopy(structured_script()), {"sentence_read_count": 1}))
        self.assertNotEqual(digest(structured_script(), {"sentence_read_count": 1}),
                            digest(structured_script(), {"sentence_read_count": 2}))

    def test_read_count_prefers_frozen_config(self):
        section = structured_script()["sections"][0]
        self.assertEqual(section_read_count(section, {"dialogue_read_count": 1}), 1)
        self.assertEqual(section_read_count(section, {"dialogue_read_count": 9}), 2)
        self.assertEqual(section_read_count({"genre": "passage"}, {}), 2)
        self.assertEqual(section_read_count({"genre": "sentence"}, {}), 1)

    def test_leak_check_works_on_structured_script(self):
        script = structured_script()
        echoed = listening_script_text(script)
        leaked = {"prompt": [{"type": "text", "text": echoed}], "options": [], "children": []}
        self.assertTrue(script_leaked_in_public(script, leaked))
        partial = {"prompt": [{"type": "text", "text": "Good morning."}], "options": [], "children": []}
        self.assertFalse(script_leaked_in_public(script, partial))
        clean = {"prompt": [{"type": "text", "text": "听后选择最佳选项。"}], "options": [], "children": []}
        self.assertFalse(script_leaked_in_public(script, clean))


class ListeningSpecFieldTests(unittest.TestCase):
    def test_listening_config_values_are_bounded_read_counts(self):
        subschema = load_schema("exam-spec.schema.json")["properties"]["listening_config"]
        jsonschema.validate({"sentence_read_count": 1, "dialogue_read_count": 3, "passage_read_count": 2}, subschema)
        jsonschema.validate({}, subschema)
        for invalid in ({"sentence_read_count": 0}, {"dialogue_read_count": 4},
                        {"passage_read_count": "two"}, {"dialogue_read_count": 2, "speed": "fast"}):
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(invalid, subschema)

    def test_author_allowlist_forwards_listening_config(self):
        from services.exam.student_generation_input import author_spec
        spec = {"listening_config": {"sentence_read_count": 2, "dialogue_read_count": 2, "extra": "drop"},
                "additional_prompt": "x"}
        forwarded = author_spec(spec)["listening_config"]
        self.assertEqual(forwarded, {"sentence_read_count": 2, "dialogue_read_count": 2})


if __name__ == "__main__":
    unittest.main()
