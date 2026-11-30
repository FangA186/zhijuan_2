import unittest

from services.reference_layout.native_question_coverage import missing_questions


def question(local_id, text, children=()):
    return {"local_id": local_id, "prompt": [{"type": "text", "text": text}],
            "children": list(children)}


class CoverageTests(unittest.TestCase):
    def test_all_present(self):
        questions = [question("q1", "第一题题干"), question("q2", "第二题题干")]
        self.assertEqual(missing_questions(questions, "第一题题干……第二题题干"), [])

    def test_dropped_child_is_reported(self):
        parent = question("q1", "阅读材料", [question("q1.1", "子题一"), question("q1.2", "子题二")])
        self.assertEqual(missing_questions([parent], "阅读材料子题一"), ["q1.2"])

    def test_whitespace_and_punctuation_are_ignored(self):
        self.assertEqual(missing_questions([question("q1", "甲 乙、丙。")], "甲乙丙"), [])

    def test_option_only_question_is_checked_by_option_text(self):
        value = {"local_id": "q1", "prompt": [], "children": [],
                 "options": [{"id": "A", "content": [{"type": "text", "text": "选项甲的内容"}]}]}
        self.assertEqual(missing_questions([value], "题目正文"), ["q1"])
        self.assertEqual(missing_questions([value], "选项甲的内容"), [])

    def test_label_prefix_difference_is_tolerated(self):
        long_text = "核心主张据墨子兼爱上补全，以法治之法易之，并说明理由。"
        self.assertEqual(missing_questions([question("q1", long_text)], long_text[4:]), [])


if __name__ == "__main__":
    unittest.main()
