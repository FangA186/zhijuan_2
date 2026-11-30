"""Score placement: template position drives where the new score label lands."""
import unittest
from io import BytesIO

from docx import Document

from services.draft_first.score_placement import (score_position, score_position_from_paragraphs,
                                                   flatten_paragraphs)
from services.draft_first.render_student import _render_node


def question(text, node_id='q1', label='1'):
    return {'node_id': node_id, 'kind': 'question', 'parent_id': None, 'order': 0,
            'number_label': label, 'text': text}


class ScorePositionDetection(unittest.TestCase):
    def test_end_start_and_prose(self):
        self.assertEqual(score_position('1.读语段，看拼音写词语。（7分）'), 'end')
        self.assertEqual(score_position('1.（7分）读语段，看拼音写词语。'), 'start')
        self.assertEqual(score_position('1.读语段，看拼音写词语。(2分)'), 'end')
        self.assertIsNone(score_position('1.按要求完成句子练习。（每题2分，共8分）'))
        self.assertIsNone(score_position('1.这道题得了6分，还有4分待扣。'))

    def test_only_numbered_stem_paragraphs_are_inspected(self):
        paragraphs = ['题干开头的材料提到每道题2分', '1.真正的题干（7分）']
        self.assertEqual(score_position_from_paragraphs(paragraphs), 'end')


class ScorePlacementRender(unittest.TestCase):
    def render(self, text, position, labels):
        doc = Document()
        doc._inplace_ascii_numbering = True
        doc._score_positions = {'q1': position} if position else {}
        node = question(text)
        _render_node(doc, {'nodes': [node]}, node, {}, None, labels)
        return doc.paragraphs[0].text

    def test_score_at_end_matches_template(self):
        self.assertEqual(self.render('观察营的报名卡上有一段自我介绍。', 'end', {'q1': '（6分）'}),
                         '1. 观察营的报名卡上有一段自我介绍。（6分）')

    def test_multi_line_stem_keeps_score_on_first_line(self):
        text = '观察营的报名卡上有一段自我介绍。\n我们的校园里有fēng fù。'
        self.assertEqual(self.render(text, 'end', {'q1': '（6分）'}),
                         '1. 观察营的报名卡上有一段自我介绍。（6分）\n我们的校园里有fēng fù。')

    def test_default_keeps_score_after_number(self):
        self.assertEqual(self.render('观察营的报名卡上有一段自我介绍。', None, {'q1': '（6分）'}),
                         '1. （6分）观察营的报名卡上有一段自我介绍。')

    def test_no_score_keeps_number_and_stem(self):
        self.assertEqual(self.render('观察营的报名卡上有一段自我介绍。', 'end', {}),
                         '1. 观察营的报名卡上有一段自我介绍。')


class InplaceScorePosition(unittest.TestCase):
    def test_direct_and_fallback_paths_place_score_at_end(self):
        from tests.word_inplace_fixtures import content, spec
        source = self._source_with_end_scores()
        paper = content()
        scoring = {'revision': 1, 'content_revision': 1, 'status': 'PROPOSED',
                   'items': [{'kind': 'question', 'points_x100': 600, 'status': 'KNOWN',
                              'owner_node_ids': ['q1']}]}
        from services.draft_first.word_inplace import build_inplace_word
        built = build_inplace_word(source, paper, spec(), scoring, None, None, show_scores=True)
        texts = [p.text for p in Document(BytesIO(built['docx'])).paragraphs]
        self.assertTrue(any(t.startswith('1. 新题一：') and t.endswith('（6分）') for t in texts), texts)
        self.assertFalse(any('（6分）新题一' in t for t in texts), texts)

    def _source_with_end_scores(self):
        from docx.shared import Cm
        document = Document()
        document.sections[0].page_width, document.sections[0].page_height = Cm(21), Cm(29.7)
        for name in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
            setattr(document.sections[0], name, Cm(2))
        document.add_paragraph('旧卷标题')
        document.add_paragraph('数学试题卷')
        document.add_paragraph('一、选择题（本大题共2小题，每小题2分，共4分）')
        document.add_paragraph('1．旧题一：只存在于旧卷的长句描述文字甲乙丙丁（7分）')
        document.add_paragraph('A．x\tB．y')
        document.add_paragraph('2．旧题二：另一段只存在于旧卷的长描述文字戊己庚辛（3分）')
        document.add_paragraph('二、解答题（本大题共1小题，共6分）')
        document.add_paragraph('3．旧题三：最后一道只存在于旧卷的独有描述文字子丑寅卯（6分）')
        buffer = BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    def test_fallback_path_places_score_at_end(self):
        from tests.test_word_preview_v2 import source_docx, content, spec
        from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
        scoring = {'revision': 1, 'content_revision': 1, 'status': 'PROPOSED',
                   'items': [{'kind': 'question', 'points_x100': 600, 'status': 'KNOWN',
                              'owner_node_ids': ['q1']}]}
        result = preview_inplace_word(source_docx(), content(), spec(), scoring=scoring)
        texts = [p.text for p in Document(BytesIO(result['docx'])).paragraphs]
        self.assertTrue(any(t.startswith('1. 新题一：') and t.endswith('（6分）') for t in texts), texts)


if __name__ == '__main__':
    unittest.main()