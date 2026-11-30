"""Offline production-core contracts; fixtures are not webpage acceptance."""
import copy
import unittest
from io import BytesIO
from zipfile import ZipFile

from docx import Document

from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public


def source(*texts):
    document = Document()
    for text in texts:
        document.add_paragraph(text)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def question():
    return {'local_id': 'q1', 'kind': 'short_answer', 'prompt': [
        {'type': 'text', 'text': '新的公开题面'}], 'options': [],
        'children': [], 'score_x100': 100, 'material_ids': [], 'answer_space_lines': 0}


class NativePublicTests(unittest.TestCase):
    def setUp(self):
        self.raw = source('旧题面', '私有原答案')
        self.structure = {'version': 1}
        self.bindings = [
            {'paragraph_id': 'xml-p1', 'action': 'replace',
             'selectors': ['q1/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'exclude'}]
        self.manifest = compile_native_manifest(self.raw, self.structure, self.bindings)

    def test_public_replaces_and_excludes_private_source(self):
        data = render_native_public(self.raw, self.structure, self.manifest, [question()])
        with ZipFile(BytesIO(data)) as package:
            xml = package.read('word/document.xml').decode()
        self.assertIn('新的公开题面', xml)
        self.assertNotIn('旧题面', xml)
        self.assertNotIn('私有原答案', xml)
        self.assertEqual(Document(BytesIO(data)).paragraphs[0].text, '新的公开题面')

    def test_source_and_structure_change_rejected(self):
        for raw, structure in [(source('other'), self.structure), (self.raw, {'version': 2})]:
            with self.assertRaises(ValueError):
                render_native_public(raw, structure, self.manifest, [question()])

    def test_unmapped_source_rejected(self):
        with self.assertRaisesRegex(ValueError, 'SOURCE_UNMAPPED'):
            compile_native_manifest(self.raw, self.structure, self.bindings[:1])

    def test_unmapped_public_content_rejected(self):
        value = question()
        value['prompt'].append({'type': 'text', 'text': '不得静默丢失'})
        with self.assertRaisesRegex(ValueError, 'PUBLIC_CONTENT_UNMAPPED'):
            render_native_public(self.raw, self.structure, self.manifest, [value])

    def test_duplicate_selector_rejected(self):
        bindings = copy.deepcopy(self.bindings)
        bindings[1] = {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q1/prompt/0']}
        manifest = compile_native_manifest(self.raw, self.structure, bindings)
        with self.assertRaisesRegex(ValueError, 'DUPLICATE'):
            render_native_public(self.raw, self.structure, manifest, [question()])

    def test_private_payload_rejected(self):
        value = question()
        value['answers'] = ['not public']
        with self.assertRaises(Exception):
            render_native_public(self.raw, self.structure, self.manifest, [value])

    def test_image_requires_complete_source_binding(self):
        from PIL import Image
        document = Document()
        picture = BytesIO()
        Image.new('RGB', (4, 4)).save(picture, format='PNG')
        picture.seek(0)
        document.add_paragraph('原图').add_run().add_picture(picture)
        output = BytesIO()
        document.save(output)
        with self.assertRaisesRegex(ValueError, 'INLINE_BINDING|IMAGE_BINDING'):
            compile_native_manifest(output.getvalue(), {}, [
                {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']}])


    def test_structured_table_cells_remain_editable(self):
        document = Document()
        table = document.add_table(rows=2, cols=2)
        for cell, value in zip((cell for row in table.rows for cell in row.cells), ['旧表头1', '旧表头2', '旧数据1', '旧数据2']):
            cell.text = value
        output = BytesIO()
        document.save(output)
        raw = output.getvalue()
        value = question()
        value['prompt'] = [{'type': 'table', 'headers': ['新表头1', '新表头2'], 'rows': [['新数据1', '新数据2']]}]
        selectors = ['q1/prompt/0/header/0', 'q1/prompt/0/header/1',
            'q1/prompt/0/cell/0/0', 'q1/prompt/0/cell/0/1']
        bindings = [{'paragraph_id': f'xml-p{index}', 'action': 'replace', 'selectors': [selector]}
            for index, selector in enumerate(selectors, 1)]
        manifest = compile_native_manifest(raw, {}, bindings)
        data = render_native_public(raw, {}, manifest, [value])
        result = Document(BytesIO(data))
        self.assertEqual([[cell.text for cell in row.cells] for row in result.tables[0].rows],
            [['新表头1', '新表头2'], ['新数据1', '新数据2']])


    def test_trusted_public_pinyin_replaces_original_image(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from PIL import Image
        from services.diagram_assets import save_diagram, load_native_diagram_png
        document = Document()
        picture = BytesIO()
        Image.new('RGB', (10, 10), 'red').save(picture, format='PNG')
        old = picture.getvalue()
        picture.seek(0)
        document.add_paragraph().add_run().add_picture(picture)
        output = BytesIO()
        document.save(output)
        raw = output.getvalue()
        from services.reference_layout.native_manifest import native_source_inventory
        rid = native_source_inventory(raw)['paragraphs'][0]['image_relationship_ids'][0]
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace',
            'selectors': [None, None], 'images': {rid: 'q1/prompt/0'}}]
        manifest = compile_native_manifest(raw, {}, bindings)
        with TemporaryDirectory() as directory, patch('services.diagram_assets.ASSET_DIR', Path(directory)):
            value = question()
            value['prompt'] = [save_diagram({'kind': 'pinyin', 'syllables': ['shū'], 'blank_count': 1})]
            result = render_native_public(raw, {}, manifest, [value], asset_resolver=load_native_diagram_png)
        with ZipFile(BytesIO(result)) as package:
            images = [package.read(name) for name in package.namelist() if name.startswith('word/media/')]
        self.assertEqual(len(images), 1)
        self.assertNotEqual(images[0], old)
        self.assertTrue(images[0].startswith(b'\x89PNG'))


class StudentArtifactBoundaryTests(unittest.TestCase):
    def test_student_mode_never_calls_teacher_renderer(self):
        from unittest.mock import patch
        from services.workbench.generated_paper import render_generated_artifacts
        job = {'status': 'COMPLETED', 'generation_mode': 'student_only',
            'slots': [{'slot_id': 's1', 'status': 'READY'}], 'spec_snapshot': {}}
        rows = [{'slot_id': 's1', 'candidate': {'public': question()}}]
        with patch('services.workbench.generated_paper._student_docx',
                return_value=(b'docx', b'pdf', {'status': 'REVIEW'})), patch(
                'services.workbench.generated_paper._teacher_script_docx') as teacher:
            artifacts, _ = render_generated_artifacts(job, rows, {}, {'version': 1})
        teacher.assert_not_called()
        self.assertEqual([item[0] for item in artifacts], ['student', 'student'])

class NativeBlankSelectorTests(unittest.TestCase):
    def setUp(self): NativePublicTests.setUp(self)

    def test_blank_null_selectors_are_equivalent_without_changing_proposal(self):
        bindings = copy.deepcopy(self.bindings)
        bindings[1] = {'paragraph_id': 'xml-p2', 'action': 'blank',
            'selectors': [None], 'images': {}, 'answer_space_for': 'q1'}
        before = copy.deepcopy(bindings)
        manifest = compile_native_manifest(self.raw, self.structure, bindings)
        self.assertEqual(bindings, before)
        self.assertEqual(manifest['entries'][1]['selectors'], [])
        self.assertEqual(manifest['entries'][1]['answer_space_for'], 'q1')
        data = render_native_public(self.raw, self.structure, manifest, [question()])
        self.assertEqual(Document(BytesIO(data)).paragraphs[1].text, '')

    def test_blank_nonnull_and_exclude_null_selectors_still_fail(self):
        for action, selectors in [('blank', ['q1/prompt/1']), ('exclude', ['q1/prompt/1']), ('exclude', [''])]:
            bindings = copy.deepcopy(self.bindings)
            bindings[1].update(action=action, selectors=selectors)
            with self.assertRaisesRegex(ValueError, 'EXCLUSION_HAS_CONTENT'):
                compile_native_manifest(self.raw, self.structure, bindings)

    def test_exclude_all_null_is_equivalent_without_retaining_source(self):
        bindings = copy.deepcopy(self.bindings)
        bindings[1]['selectors'] = [None]
        manifest = compile_native_manifest(self.raw, self.structure, bindings)
        self.assertEqual(manifest['entries'][1]['selectors'], [])
        self.assertEqual(bindings[1]['selectors'], [None])
        data = render_native_public(self.raw, self.structure, manifest, [question()])
        self.assertEqual(len(Document(BytesIO(data)).paragraphs), 1)
