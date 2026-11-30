"""End-to-end deterministic bridge: PaperContent -> native render -> student DOCX."""
import unittest
from io import BytesIO
from zipfile import ZipFile

from docx import Document

from services.draft_first.native_bridge import draft_content_to_native
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public


def source():
    document = Document()
    document.add_paragraph('旧题面')
    document.add_paragraph('私有原答案')
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def paper_content():
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 5, 'title': '卷',
            'status': 'EDITABLE_DRAFT', 'completeness_issues': [],
            'nodes': [
                {'node_id': 's1', 'kind': 'section', 'parent_id': None, 'order': 0,
                 'number_label': None, 'text': '一、积累', 'asset': None, 'source_refs': []},
                {'node_id': 'q1', 'kind': 'question', 'parent_id': 's1', 'order': 0,
                 'number_label': None, 'text': '新的公开题面', 'asset': None, 'source_refs': []},
            ]}


def scoring():
    return {'items': [{'item_id': 'i1', 'kind': 'question', 'owner_node_ids': ['q1'],
                       'points_x100': 100, 'status': 'KNOWN'}]}


class DraftNativeRenderTests(unittest.TestCase):
    def test_draft_content_renders_through_native_pipeline(self):
        questions, unknowns = draft_content_to_native(paper_content(), scoring())
        self.assertEqual(unknowns, [])
        self.assertEqual(questions[0]['local_id'], 'q1')
        raw = source()
        manifest = compile_native_manifest(raw, {'version': 1}, [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'exclude'}])
        data = render_native_public(raw, {'version': 1}, manifest, questions)
        with ZipFile(BytesIO(data)) as package:
            xml = package.read('word/document.xml').decode()
        self.assertIn('新的公开题面', xml)
        self.assertNotIn('旧题面', xml)
        self.assertNotIn('私有原答案', xml)
        self.assertEqual(Document(BytesIO(data)).paragraphs[0].text, '新的公开题面')

    def test_unmapped_answerable_node_blocks_render_input(self):
        questions, unknowns = draft_content_to_native(paper_content(), scoring())
        raw = source()
        manifest = compile_native_manifest(raw, {'version': 1}, [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'exclude'}])
        extra = {**questions[0], 'prompt': questions[0]['prompt'] + [
            {'type': 'text', 'text': '额外的未绑定内容'}]}
        with self.assertRaisesRegex(ValueError, 'UNMAPPED'):
            render_native_public(raw, {'version': 1}, manifest, [extra])


if __name__ == '__main__':
    unittest.main()