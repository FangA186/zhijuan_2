"""Regression for the independent-review defects F1/F3/F4/F5."""
import unittest
from copy import deepcopy
from docx import Document
from io import BytesIO

from services.draft_first.input import _resolve_region
from services.draft_first.docx_helpers import node_bookmark
from services.draft_first.repository_read import DraftReadMixin
from services.draft_first.render_student import student_docx, answer_sheet_docx
from services.draft_first.validation import validate_paper
from tests.test_draft_render import content, scoring as scoring_fixture


def paragraphs(data):
    return '\n'.join(p.text for p in Document(BytesIO(data)).paragraphs)


class DraftReviewFixTests(unittest.TestCase):
    def test_region_label_string_resolves_to_trusted_object(self):
        region = _resolve_region('陕西省宝鸡市')
        self.assertEqual(set(region), {'province_code', 'city_code', 'data_version'})
        with self.assertRaises(ValueError):
            _resolve_region('')
        with self.assertRaises(ValueError):
            _resolve_region('不存在的地方')

    def test_answer_sheet_keeps_each_subquestion_number(self):
        paper = deepcopy(content())
        paper['nodes'] = [n for n in paper['nodes'] if n['node_id'] in ('s1', 'q1')]
        for i in (1, 2):
            paper['nodes'].append({'node_id': f'q1-{i}', 'kind': 'subquestion', 'parent_id': 'q1',
                'order': i - 1, 'number_label': f'1({i})', 'text': f'小问{i}', 'asset': None, 'source_refs': []})
        validate_paper(paper)
        text = paragraphs(answer_sheet_docx(paper, {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, None, {}, None, confirmed=True))
        self.assertIn('1(1)', text)
        self.assertIn('1(2)', text)

    def test_independent_score_is_visible_in_confirmed_student_paper(self):
        paper = deepcopy(content())
        paper['nodes'].append({'node_id': 'writing', 'kind': 'paragraph', 'parent_id': 's1',
            'order': 9, 'number_label': None, 'text': '书写评价', 'asset': None, 'source_refs': []})
        validate_paper(paper)
        scoring = scoring_fixture()
        scoring['items'][0].update(item_id='writing-score', kind='independent', owner_node_ids=['writing'])
        text = paragraphs(student_docx(paper, {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, scoring, {}, None, confirmed=True))
        self.assertIn('2分', text)

    def test_manifest_bookmark_matches_rendered_docx(self):
        paper = content()
        entry = next(x for x in DraftReadMixin._manifest(paper)['nodes'] if x['node_id'] == 'q1')
        raw = student_docx(paper, {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, None, {}, None, confirmed=False)
        doc = Document(BytesIO(raw))
        actual = set(doc._element.xpath('//w:bookmarkStart/@w:name'))
        self.assertEqual(entry['docx_bookmark'], node_bookmark('q1'))
        self.assertIn(entry['docx_bookmark'], actual)


if __name__ == '__main__':
    unittest.main()
