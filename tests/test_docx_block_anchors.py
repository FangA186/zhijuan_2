"""Anchors keep DOCX paragraphs attached to real rendered lines, or stay open."""
import unittest

from services.reference_layout.docx_block_anchors import anchor_bbox, anchor_blocks


def pages(*texts):
    return [{"lines": [{"text": text, "bbox": [10, 20 + index * 20, 200, 34 + index * 20]}
                       for index, text in enumerate(texts)]}]


def block(source_id, text, **extra):
    return {"source_id": source_id, "type": "text", "text": text, **extra}


class AnchorTests(unittest.TestCase):
    def test_exact_single_line_is_anchored(self):
        anchors, missing = anchor_blocks([block('b1', '一、选择题')], pages('一、选择题'))
        self.assertEqual(missing, 0)
        self.assertEqual(anchors['b1'][0]['page'], 1)

    def test_wrapped_paragraph_anchors_on_contiguous_run(self):
        anchors, missing = anchor_blocks(
            [block('b1', '阅读下面的材料，回答后面的问题。材料一：关于人工智能的讨论')],
            pages('阅读下面的材料，回答后面的问题。', '材料一：关于人工智能的讨论'))
        self.assertEqual(missing, 0)
        self.assertEqual(len(anchors['b1']), 2)
        self.assertEqual(anchor_bbox(anchors['b1'])['height'], 34)

    def test_short_first_line_still_starts_a_wrapped_paragraph(self):
        anchors, missing = anchor_blocks(
            [block('b1', '32÷8－4 32÷（8－4） 199×7')],
            pages('32÷8－4', '32÷（8－4）', '199×7'))
        self.assertEqual(missing, 0)
        self.assertEqual(len(anchors['b1']), 3)

    def test_repeated_short_label_stays_unlocated(self):
        anchors, missing = anchor_blocks([block('b1', '题号')], pages('题号', '题号'))
        self.assertEqual(missing, 1)
        self.assertNotIn('b1', anchors)

    def test_forward_cursor_prefers_later_occurrence(self):
        anchors, _ = anchor_blocks(
            [block('b1', '第一题题干文字'), block('b2', '重复的选项文本内容')],
            [{"lines": [
                {"text": "第一题题干文字", "bbox": [10, 20, 200, 34]},
                {"text": "重复的选项文本内容", "bbox": [10, 60, 200, 74]},
                {"text": "重复的选项文本内容", "bbox": [10, 100, 200, 114]}]}])
        self.assertEqual(anchors['b2'][0]['bbox'][1], 60)

    def test_option_run_split_across_lines_is_anchored(self):
        anchors, missing = anchor_blocks(
            [block('b1', 'A. 4B. 10C. 16D. 20')],
            pages('A. 4', 'B. 10', 'C. 16', 'D. 20'))
        self.assertEqual(missing, 0)
        self.assertEqual(len(anchors['b1']), 4)

    def test_repeated_option_run_stays_unlocated(self):
        anchors, missing = anchor_blocks(
            [block('b1', 'A. 4B. 10')], pages('A. 4', 'A. 4', 'B. 10'))
        self.assertEqual(missing, 1)

    def test_table_row_cell_can_anchor_a_table(self):
        value = {"source_id": "t1", "type": "table", "rows": [["得分", "一"]]}
        anchors, missing = anchor_blocks([value], pages('得分', '一'))
        self.assertEqual(missing, 0)
        self.assertIn('t1', anchors)

    def test_non_contained_text_is_not_guessed(self):
        anchors, missing = anchor_blocks([block('b1', '完全不同的一段文字内容')], pages('别的内容'))
        self.assertEqual(missing, 1)
        self.assertEqual(anchors, {})


if __name__ == '__main__':
    unittest.main()
