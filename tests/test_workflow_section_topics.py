"""ExamSpec section projection must respect its bounded topics field."""
import unittest

from services.workbench.workflow_sections import SECTION_TOPIC_LIMIT, _sections


def template(slot_topics=()):
    return {"structure": {"sections": [
        {"section_id": "s1", "title": "一", "question_type": "single_choice",
         "item_scores_x100": [100, 100], "total_score_x100": 200,
         "slots": [{"target_topic": topic} for topic in slot_topics]},
    ]}}


class SectionProjectionTests(unittest.TestCase):
    def test_large_whole_book_scope_is_capped(self):
        topics = [f"第{i}课" for i in range(1, 34)]
        sections = _sections(template(), topics)
        self.assertEqual(len(sections[0]["topics"]), SECTION_TOPIC_LIMIT)
        self.assertEqual(sections[0]["topics"][0], "第1课")

    def test_section_prefers_its_own_scoped_targets(self):
        sections = _sections(template(["第2课", "第3课"]), ["第1课", "第2课", "第3课"])
        self.assertEqual(sections[0]["topics"], ["第2课", "第3课"])

    def test_out_of_scope_targets_fall_back_to_shared_scope(self):
        sections = _sections(template(["别册内容"]), ["第1课", "第2课"])
        self.assertEqual(sections[0]["topics"], ["第1课", "第2课"])


if __name__ == "__main__":
    unittest.main()
