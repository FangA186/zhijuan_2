"""Section lead-in trim: explicit paragraphs only, no keyword filter, no model call."""
from unittest import TestCase

from services.draft_first.scope_trim import ScopeTrimError, trim_document


def content():
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 4,
            'title': '三年级语文测试卷', 'status': 'EDITABLE_DRAFT',
            'nodes': [
                {'node_id': 'sec1', 'kind': 'section', 'parent_id': None, 'order': 0,
                 'text': '积累与运用（47分）\n开场白：观察营开营啦。\n温馨提示：满分100分。'},
                {'node_id': 'sec2', 'kind': 'section', 'parent_id': None, 'order': 1,
                 'text': '阅读理解（28分）\n请阅读下面的材料，完成18～24题。'},
                {'node_id': 'q1', 'kind': 'question', 'parent_id': 'sec1', 'order': 0,
                 'text': '第1题', 'number_label': '1'},
            ]}


class ScopeTrimTests(TestCase):
    def test_named_lines_are_removed_and_title_kept(self):
        trimmed, removed = trim_document(content(), {'sec1': ['开场白：观察营开营啦。',
                                                              '温馨提示：满分100分。']})
        section = trimmed['nodes'][0]
        self.assertEqual(section['text'], '积累与运用（47分）')
        self.assertEqual(removed['sec1'], ['开场白：观察营开营啦。', '温馨提示：满分100分。'])
        self.assertEqual(trimmed['nodes'][1]['text'], content()['nodes'][1]['text'])
        self.assertEqual(trimmed['nodes'][2]['text'], '第1题')

    def test_required_instruction_line_is_kept_when_not_named(self):
        trimmed, removed = trim_document(content(), {'sec1': ['开场白：观察营开营啦。']})
        self.assertEqual(removed['sec1'], ['开场白：观察营开营啦。'])
        self.assertEqual(trimmed['nodes'][1]['text'],
                         '阅读理解（28分）\n请阅读下面的材料，完成18～24题。')

    def test_unknown_line_is_rejected(self):
        with self.assertRaises(ScopeTrimError):
            trim_document(content(), {'sec1': ['并不存在的导语']})

    def test_title_cannot_be_removed(self):
        with self.assertRaises(ScopeTrimError):
            trim_document(content(), {'sec1': ['积累与运用（47分）', '开场白：观察营开营啦。',
                                                  '温馨提示：满分100分。']})

    def test_non_section_node_is_rejected(self):
        with self.assertRaises(ScopeTrimError):
            trim_document(content(), {'q1': ['第1题']})
