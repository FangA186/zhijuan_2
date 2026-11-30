"""Trusted generation boundaries for confirmed-template expansion."""
import copy
import json
from pathlib import Path
import unittest

from services.blueprint.generator import BlueprintGenerator
from services.exam.generation_context import author_input
from services.exam.template_structure import safe_template_structure
from services.validators import validate_candidate

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class GenerationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.spec = fixture("dev08-chinese-spec.json")
        self.template = fixture("dev08-template-snapshot.json")
        self.template["structure"] = safe_template_structure(self.template["structure"])

    def test_template_and_regular_plans_reject_topics_outside_confirmed_scope(self):
        for context in (None, self.template):
            spec = copy.deepcopy(self.spec)
            spec["subject_code"], spec["subject_label"] = "math", "数学"
            spec["taught_scope"]["topics"] = ["已选代数考点"]
            for section in spec["sections"]:
                section["topics"] = ["未选择的概率考点"]
            with self.subTest(template=bool(context)), self.assertRaisesRegex(ValueError, "taught_scope.topics"):
                BlueprintGenerator.generate(spec, template_context=context)

    def test_material_children_must_match_frozen_type_and_score(self):
        plan = BlueprintGenerator.generate(self.spec, template_context=self.template)
        slot = plan["slots"][0]
        candidate = author_input(self.spec, slot, "group-check")["output_skeleton"]
        for answer in candidate["private"]["answers"]:
            answer["accepted_answers"] = [{"value": "合成答案", "format": "text", "conditions": "合理即可"}]

        changed_score = copy.deepcopy(candidate)
        children = changed_score["public"]["children"]
        children[0]["score_x100"], children[1]["score_x100"] = children[1]["score_x100"], children[0]["score_x100"]
        for question, answer in zip(children, changed_score["private"]["answers"], strict=True):
            answer["rubric"][0]["score_x100"] = question["score_x100"]
        score_checks = validate_candidate(changed_score, slot, self.spec)
        self.assertEqual(next(c["status"] for c in score_checks["rule_checks"]
                              if c["check_code"] == "SHARED_MATERIAL_BINDING"), "FAIL")

        changed_kind = copy.deepcopy(candidate)
        children = changed_kind["public"]["children"]
        children[0]["kind"], children[1]["kind"] = children[1]["kind"], children[0]["kind"]
        kind_checks = validate_candidate(changed_kind, slot, self.spec)
        self.assertEqual(next(c["status"] for c in kind_checks["rule_checks"]
                              if c["check_code"] == "SHARED_MATERIAL_BINDING"), "FAIL")

        for field, value in (("template_slot_id", "replaced-slot"), ("order", 44)):
            changed = copy.deepcopy(candidate)
            changed["public"]["children"][0][field] = value
            checks = validate_candidate(changed, slot, self.spec)
            self.assertEqual(next(c["status"] for c in checks["rule_checks"]
                                  if c["check_code"] == "SHARED_MATERIAL_BINDING"), "FAIL")

    def test_all_ui_poetry_presets_match_their_exact_book_title(self):
        import re
        from services.validators.candidate import _poem_key
        source = (Path(__file__).resolve().parents[1] / "apps/web/src/components/chinesePresets.ts").read_text()
        labels = re.findall(r"'([^']*《[^']*?》[^']*)'", source)
        self.assertTrue(labels)
        for index, label in enumerate(labels):
            match = re.search(r"《([^》]+)》", label)
            self.assertIsNotNone(match, label)
            title = match.group(1)
            self.assertEqual(_poem_key(label), title)
            spec = copy.deepcopy(self.spec)
            spec["chinese_config"]["poetry_list"] = [label]
            template = copy.deepcopy(self.template)
            slot = BlueprintGenerator.generate(spec, template_context=template)["slots"][0]
            candidate = author_input(spec, slot, f"preset-{index}")["output_skeleton"]
            candidate["public"]["children"][0]["prompt"] = [{"type": "text", "text": f"阅读《{title}》后作答。"}]
            for answer in candidate["private"]["answers"]:
                answer["accepted_answers"] = [{"value": "合成答案", "format": "text", "conditions": "合理即可"}]
            checked = validate_candidate(candidate, slot, spec, reference_text=["独立对照文本。"])
            content = next(c for c in checked["rule_checks"] if c["check_code"] == "CHINESE_POETRY_CONTENT")
            self.assertEqual(content["status"], "PASS", label)

        self.assertNotEqual(_poem_key("《后赤壁赋》苏轼"), _poem_key("《赤壁赋》苏轼"))

        spec["chinese_config"]["poetry_list"] = ["《赤壁赋》苏轼"]
        slot = BlueprintGenerator.generate(spec, template_context=self.template)["slots"][0]
        candidate = author_input(spec, slot, "suffix-check")["output_skeleton"]
        candidate["public"]["children"][0]["prompt"] = [{"type": "text", "text": "阅读《后赤壁赋》后分析。"}]
        for answer in candidate["private"]["answers"]:
            answer["accepted_answers"] = [{"value": "合成答案", "format": "text", "conditions": "合理即可"}]
        check = validate_candidate(candidate, slot, spec, reference_text=["原卷引用《后赤壁赋》"])
        self.assertEqual(next(c["status"] for c in check["rule_checks"]
                              if c["check_code"] == "CHINESE_POETRY_CONTENT"), "FAIL")

    def test_copied_poetry_question_is_not_exempt_as_a_short_quote(self):
        from services.validators.originality import check_originality
        question = "在《赤壁赋》的第二段中，客人吹奏洞箫后，主人苏轼由欢乐转为忧伤，这一情绪变化在叙事中承担怎样的过渡作用？"
        slot = {"chinese_binding": {"kind": "poetry", "allowed_works": ["《赤壁赋》苏轼"]}}
        public = {"prompt": [{"type": "text", "text": question}], "options": [], "children": []}
        for value in (question, question.replace("？", "")):
            public["prompt"][0]["text"] = value
            result = check_originality(public, [question], slot)
            self.assertEqual((result[0], result[2]), ("FAIL", "REFERENCE_DUPLICATE"))

    def test_material_parent_quote_with_question_mark_stays_review(self):
        from services.validators.originality import check_originality
        slot = {"chinese_binding": {"kind": "poetry", "allowed_works": ["《赤壁赋》苏轼"]}}
        quote = "苏子愀然，正襟危坐，而问客曰：‘何为其然也？’"
        material = {"kind": "material_group", "prompt": [
            {"type": "text", "text": "阅读《赤壁赋》节选。"}, {"type": "text", "text": quote}],
            "options": [], "children": []}
        self.assertEqual(check_originality(material, [quote], slot)[::2], ("REVIEW", "POETRY_QUOTE"))
        short_without_title = {"kind": "material_group", "prompt": [{"type": "text", "text": quote}],
                               "options": [], "children": []}
        self.assertEqual(check_originality(short_without_title, [quote], slot)[::2],
                         ("REVIEW", "POETRY_QUOTE"))

        long_excerpt = ("壬戌之秋，七月既望，苏子与客泛舟游于赤壁之下。清风徐来，水波不兴。举酒属客，诵明月之诗，"
                        "歌窈窕之章。少焉，月出于东山之上，徘徊于斗牛之间。白露横江，水光接天。纵一苇之所如，"
                        "凌万顷之茫然。浩浩乎如冯虚御风，而不知其所止；飘飘乎如遗世独立，羽化而登仙。"
                        "于是饮酒乐甚，扣舷而歌之。歌曰：桂棹兮兰桨，击空明兮溯流光。")
        long_material = {"kind": "material_group", "prompt": [
            {"type": "text", "text": "阅读《赤壁赋》节选。"}, {"type": "text", "text": long_excerpt}],
            "options": [], "children": []}
        self.assertEqual(check_originality(long_material, [long_excerpt], slot)[::2], ("REVIEW", "POETRY_QUOTE"))

        source = "在《赤壁赋》的第二段中，客人吹奏洞箫后，主人苏轼由欢乐转为忧伤，这一情绪变化在叙事中承担怎样的过渡作用？"
        parent_question = {"kind": "material_group", "prompt": [
            {"type": "text", "text": "阅读《赤壁赋》节选。"}, {"type": "text", "text": source}],
            "options": [], "children": []}
        root_copy = check_originality(parent_question, [source], slot)
        self.assertEqual((root_copy[0], root_copy[2]), ("FAIL", "REFERENCE_DUPLICATE"))
        child = {"kind": "short_answer", "prompt": [{"type": "text", "text": source}],
                 "options": [], "children": []}
        group = {"kind": "material_group", "prompt": [{"type": "text", "text": "阅读《赤壁赋》节选。"}],
                 "options": [], "children": [child]}
        exact = check_originality(group, [source], slot)
        self.assertEqual((exact[0], exact[2]), ("FAIL", "REFERENCE_DUPLICATE"))
        near = copy.deepcopy(group)
        near["children"][0]["prompt"][0]["text"] = source.replace("承担", "起到")
        similar = check_originality(near, [source], slot)
        self.assertEqual((similar[0], similar[2]), ("REVIEW", "REFERENCE_SIMILARITY"))

        unmarked_text = "早晨，青年整理完书架后走到窗边，观察雨水沿着旧街的屋檐落下。"
        unmarked = {"kind": "material_group", "prompt": [{"type": "text", "text": unmarked_text}],
                    "options": [], "children": []}
        result = check_originality(unmarked, [unmarked_text], {})
        self.assertEqual((result[0], result[2]), ("FAIL", "REFERENCE_DUPLICATE"))


if __name__ == "__main__":
    unittest.main()
