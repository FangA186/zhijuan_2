"""Reading volume facts: structure and Chinese body counts, no cross-grade copy."""
from io import BytesIO
from unittest import TestCase

from docx import Document

from services.draft_first.reading_volume import current_reading_volumes, reference_reading_volumes


def _docx():
    document = Document()
    document.add_paragraph('一、积累与运用（10分）')
    document.add_paragraph('1.写词语（2分）')
    document.add_paragraph('二、阅读理解（20分）')
    document.add_paragraph('（一）课内阅读，完成1～2题（10分）')
    document.add_paragraph('春日')
    document.add_paragraph('春天来了，草地绿了，花儿开了，小鸟在树上唱歌，孩子们在草地上奔跑。')
    document.add_paragraph('1.短文写了哪些景物？（2分）')
    document.add_paragraph('A．草地　B．花朵')
    document.add_paragraph('2.孩子们在做什么？（3分）')
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _content():
    return {'nodes': [
        {'node_id': 'sm', 'kind': 'shared_material', 'parent_id': 'sec', 'order': 0,
         'text': '（一）课内阅读（5分）\n春日\n春天来了，草地绿了，花儿开了。'},
        {'node_id': 'q1', 'kind': 'question', 'parent_id': 'sm', 'order': 0,
         'number_label': '1', 'text': '短文写了哪些景物？'},
        {'node_id': 'q2', 'kind': 'question', 'parent_id': 'sm', 'order': 1,
         'number_label': '2', 'text': '孩子们在做什么？'},
    ]}


class ReadingVolumeTests(TestCase):
    def test_reference_volumes_skip_non_reading_sections_and_options(self):
        groups = reference_reading_volumes(_docx())
        self.assertEqual(len(groups), 1)
        group = groups[0]
        self.assertEqual(group['title'], '春日')
        self.assertEqual(group['paragraphs'], 1)
        self.assertEqual(group['characters'], 28)
        self.assertEqual(group['questions'], 2)
        self.assertEqual(group['score_x100'], 500)

    def test_current_volumes_count_material_body_only(self):
        groups = current_reading_volumes(_content())
        self.assertEqual(groups[0]['paragraphs'], 1)
        self.assertEqual(groups[0]['characters'], 12)
        self.assertEqual(groups[0]['questions'], 2)

    def test_no_reference_docx_returns_empty(self):
        self.assertEqual(reference_reading_volumes(None), [])
