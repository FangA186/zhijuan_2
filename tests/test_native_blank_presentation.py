"""A frozen table response marker may represent the same generated empty slot."""
import copy
import unittest
from io import BytesIO
from docx import Document
from docx.shared import Pt
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question


class NativeBlankPresentationTests(unittest.TestCase):
    def fixture(self, source='①', generated='____', role='response_blank', table=True):
        doc = Document()
        doc.add_paragraph('旧题干')
        paragraph = doc.add_table(1, 1).cell(0, 0).paragraphs[0] if table else doc.add_paragraph()
        paragraph.add_run(source).font.size = Pt(12)
        stream = BytesIO(); doc.save(stream)
        raw = stream.getvalue()
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q1/prompt/1']}]
        manifest = compile_native_manifest(raw, {'version': 1}, bindings)
        public = question()
        public['prompt'].append({'type': 'text', 'text': generated})
        components = {'q1/prompt/0': {'role': 'question_stem'},
            'q1/prompt/1': {'role': role, 'table_coordinates': {'table': 0, 'row': 0, 'column': 0, 'column_span': 1}}}
        return raw, manifest, public, components

    def render(self, **kwargs):
        raw, manifest, public, components = self.fixture(**kwargs)
        before = copy.deepcopy(public)
        report = {}
        data = render_native_public(raw, {'version': 1}, manifest, [public],
            semantic_components=components, presentation_report=report)
        self.assertEqual(public, before)
        return Document(BytesIO(data)), report, (raw, manifest, public, components)

    def test_circled_source_blank_replaces_only_underscore_presentation(self):
        doc, report, _ = self.render()
        cell = doc.tables[0].cell(0, 0)
        self.assertEqual(cell.text, '①')
        self.assertEqual(cell.paragraphs[0].runs[0].font.size, Pt(12))
        proof = report['response_blank_presentation']['representations'][0]
        self.assertEqual(proof['selector'], 'q1/prompt/1')
        self.assertEqual(proof['role'], 'response_blank')
        self.assertEqual(proof['source_text_sha256'], proof['rendered_text_sha256'])
        self.assertNotEqual(proof['generated_text_sha256'], proof['rendered_text_sha256'])
        from services.reference_layout.native_semantics_public import semantic_text_matches
        requirement = {'role': 'response_blank', 'max_characters': 4}
        self.assertTrue(semantic_text_matches('____', requirement))
        self.assertTrue(semantic_text_matches(cell.text, requirement))

    def test_substantive_or_mixed_generated_content_and_other_roles_are_unchanged(self):
        for kwargs in ({'generated': '答案'}, {'generated': '__文字__'}, {'generated': '②___'},
                       {'generated': '①___'}, {'role': 'table_cell'}, {'role': 'question_stem'},
                       {'source': '①原题文字'}, {'source': '___'}, {'source': '①②'}):
            with self.subTest(kwargs=kwargs):
                doc, report, _ = self.render(**kwargs)
                self.assertEqual(doc.tables[0].cell(0, 0).text, kwargs.get('generated', '____'))
                self.assertFalse(report.get('response_blank_presentation', {}).get('representations'))

    def test_body_or_image_part_cannot_use_table_blank_presentation(self):
        doc, report, values = self.render(table=False)
        self.assertEqual(doc.paragraphs[1].text, '____')
        self.assertFalse(report.get('response_blank_presentation', {}).get('representations'))
        from services.reference_layout.native_blank_presentation import present_response_blanks
        raw, manifest, _, components = self.fixture()
        source = Document(BytesIO(raw)).tables[0].cell(0, 0).paragraphs[0]._p
        entry = {**manifest['entries'][1], 'images': {'rIdX': 'q1/prompt/1'}}
        self.assertEqual(present_response_blanks(source, entry, ['____'], components), ['____'])

    def test_blank_presentation_does_not_allow_unmapped_public_atoms(self):
        raw, manifest, public, components = self.fixture()
        public['prompt'].append({'type': 'text', 'text': '额外实质题干'})
        with self.assertRaisesRegex(ValueError, 'NATIVE_PUBLIC_CONTENT_UNMAPPED'):
            render_native_public(raw, {'version': 1}, manifest, [public], semantic_components=components)


if __name__ == '__main__': unittest.main()
