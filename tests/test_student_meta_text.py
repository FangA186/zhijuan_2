"""Authoring meta-text must not reach a student paper."""
import unittest

from services.exam.student_meta_text import meta_text_hits


def paper(*texts, table=None):
    blocks = [{"type": "text", "text": text} for text in texts] or []
    if table:
        blocks.append({"type": "table", "headers": table[0], "rows": table[1:]})
    return {"local_id": "q1", "kind": "short_answer", "prompt": blocks,
            "options": [], "children": []}


class MetaTextTests(unittest.TestCase):
    def test_prompt_leak_is_detected(self):
        hits = meta_text_hits(paper("材料二（以下为命题者拟写）：……"))
        self.assertIn("PROMPT_LEAK", [code for code, _ in hits])

    def test_model_instruction_is_detected(self):
        hits = meta_text_hits(paper("以下材料由命题者编写，供学生阅读"))
        self.assertTrue({"PROMPT_LEAK", "MODEL_INSTRUCTION"} & {code for code, _ in hits})

    def test_answer_or_rubric_text_is_detected(self):
        for text in ("参考答案：①②③", "【解析】本题考查……", "评分标准：每点2分"):
            self.assertTrue(meta_text_hits(paper(text)), text)

    def test_clean_student_text_passes(self):
        self.assertEqual(meta_text_hits(paper("阅读下面的材料，完成1—5题。")), [])

    def test_option_and_table_cells_are_scanned(self):
        value = paper("正常题干", table=[["题号", "答案要点"], ["1", "参考答案"]])
        value["options"] = [{"id": "A", "content": [{"type": "text", "text": "命题者提示"}]}]
        self.assertGreaterEqual(len(meta_text_hits(value)), 2)


if __name__ == "__main__":
    unittest.main()
