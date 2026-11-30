import unittest
from docx import Document
from docx.oxml.ns import qn
from services.draft_first.blank_space_contract import long_answer_rows, blank_space_rows
from services.draft_first.answer_lines import render_long_answer


def node(text):
    return {'node_id': 'a', 'kind': 'answer_space', 'text': text, 'parent_id': None, 'order': 0}


class LongAnswerPlan(unittest.TestCase):
    def test_label_only_attaches_to_first_rule(self):
        rows = long_answer_rows(node('修改后的句子：\n' + '_' * 48 + '\n' + '_' * 48))
        self.assertEqual([row['label'] for row in rows], ['修改后的句子：', None])

    def test_label_and_rule_on_one_line(self):
        rows = long_answer_rows(node('推荐语：' + '_' * 40 + '\n' + '_' * 48))
        self.assertEqual([row['label'] for row in rows], ['推荐语：', None])

    def test_pure_rule_rows_have_no_label(self):
        rows = long_answer_rows(node('_' * 48 + '\n' + '_' * 48))
        self.assertEqual(rows, [{'label': None, 'rule': True}, {'label': None, 'rule': True}])

    def test_generic_answer_area_marker_defers_to_blank(self):
        self.assertIsNone(long_answer_rows(node('作答区：\n______')))
        self.assertEqual(blank_space_rows(node('作答区：\n______')), 3)

    def test_short_inline_blank_and_mixed_prose_stay_inline(self):
        self.assertIsNone(long_answer_rows(node('请画出函数图象：____')))
        self.assertIsNone(long_answer_rows(node('说明理由\n____')))


class LongAnswerRender(unittest.TestCase):
    def test_labelled_rule_is_full_width_without_literal_underscores(self):
        doc = Document()
        elements = render_long_answer(doc, node('推荐语：' + '_' * 40 + '\n' + '_' * 48))
        self.assertEqual(len(elements), 2)
        body = doc.element.body
        self.assertTrue(elements[0].xpath('.//w:bookmarkStart'))
        for paragraph in elements:
            tab = paragraph.xpath('./w:pPr/w:tabs/w:tab')
            self.assertEqual(len(tab), 1)
            self.assertEqual(tab[0].get(qn('w:val')), 'right')
            self.assertEqual(tab[0].get(qn('w:leader')), 'underscore')
            text = ''.join(node.text or '' for node in paragraph.iter(qn('w:t')))
            self.assertNotIn('_' * 40, text)
        self.assertEqual(''.join(n.text or '' for n in elements[0].iter(qn('w:t'))), '推荐语：')

    def test_plain_rules_keep_minimum_response_rows(self):
        doc = Document()
        elements = render_long_answer(doc, node('_' * 48 + '\n' + '_' * 48))
        # Two rule lines round up to the shared minimum of three writable rows.
        self.assertEqual(len(elements), 3)
        self.assertTrue(elements[0].xpath('.//w:bookmarkStart'))
        for paragraph in elements:
            self.assertFalse(any(n.text for n in paragraph.iter(qn('w:t'))))

    def test_generic_marker_is_not_a_long_answer(self):
        self.assertIsNone(render_long_answer(Document(), node('作答区：\n______')))

    def test_student_render_routes_labelled_answer_to_full_width(self):
        from services.draft_first.render_student import _render_node
        doc = Document()
        answer = {'node_id': 'a', 'kind': 'answer_space', 'parent_id': 'q', 'order': 0,
                  'number_label': None, 'text': '推荐语：' + '_' * 40 + '\n' + '_' * 48}
        question = {'node_id': 'q', 'kind': 'question', 'parent_id': None, 'order': 0,
                    'number_label': '1', 'text': '写一句推荐语。'}
        _render_node(doc, {'nodes': [question, answer]}, question, {}, None, {})
        rules = [p for p in doc.paragraphs
                 if p._p.xpath('./w:pPr/w:tabs/w:tab[@w:leader="underscore"]')]
        self.assertEqual(len(rules), 2)
        self.assertFalse(any('_' * 40 in p.text for p in doc.paragraphs))


if __name__ == '__main__':
    unittest.main()