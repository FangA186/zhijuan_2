"""Real OOXML rendering integrates frozen v2 numbering and exact boolean options."""
from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import patch
from docx import Document
from pypdf import PdfWriter
from services.reference_layout.native_manifest import compile_native_manifest, digest
from services.reference_layout.native_numbering_roles import compile_numbering_role
from services.reference_layout.native_boolean_presentation import compose_boolean_options
from services.reference_layout.native_public import public_atoms
from services.workbench.native_generated import render_native_generated
from tests.test_native_public_renderer import question, source


class SemanticBooleanIntegrationTests(unittest.TestCase):
    def fixture(self):
        raw = source('17．判断下列说法。', '（1）旧判断题。')
        child = {'id': 'q17_1', 'number_label': '（1）'}
        parent = {'id': 'q17', 'number_label': '17', 'children': [child]}
        structure = {'sections': [{'questions': [parent]}]}
        manifest = compile_native_manifest(raw, structure, [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q17/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q17_1/prompt/0']}])
        nodes = {'q17': parent, 'q17_1': child}
        numbering = {selector: compile_numbering_role(text, owner, nodes) for selector, text, owner in [
            ('q17/prompt/0', '17．判断下列说法。', 'q17'),
            ('q17_1/prompt/0', '（1）旧判断题。', 'q17_1')]}
        components = {selector: {'role': 'question_heading' if owner == 'q17' else 'question_stem',
            'label_owner_id': owner, 'numbering_role': numbering[selector]}
            for selector, owner in [('q17/prompt/0', 'q17'), ('q17_1/prompt/0', 'q17_1')]}
        node = question(); node.update(local_id='generated', kind='true_false')
        node['prompt'] = [{'type': 'text', 'text': '判断新的说法。'}, {'type': 'text', 'text': '新的判断命题。'}]
        node['options'] = [{'id': key, 'content': [{'type': 'text', 'text': text}]}
                           for key, text in [('yes', '正确'), ('no', '错误')]]
        aliases = {'q17/prompt/0': 'generated/prompt/0', 'q17_1/prompt/0': 'generated/prompt/1'}
        return raw, structure, manifest, numbering, components, node, aliases

    def test_generated_render_passes_profile_and_preserves_all_visible_atoms(self):
        raw, structure, manifest, numbering, components, node, aliases = self.fixture()
        native = {'manifest': manifest, 'semantic_profile': {'numbering_roles': numbering, 'components': components},
            'system_validation': {'status': 'DRAFT_ONLY_READY', 'manifest_digest': manifest['manifest_digest'],
            'source_validation_digest': digest(manifest['source_validation']),
            'renderer_version': manifest['source_validation']['renderer_version'], 'publication_approved': False}}
        record = {'native_template': native, 'question_aliases': {'q17': 'generated', 'q17_1': 'generated'},
                  'selector_aliases': aliases}
        writer = PdfWriter(); writer.add_blank_page(width=100, height=100)
        buf = BytesIO(); writer.write(buf)
        with patch('services.workbench.native_generated.docx_to_pdf', return_value=buf.getvalue()), \
                patch('services.reference_layout.native_pdf_gate.validate_native_pdf',
                      return_value={'status': 'PASS', 'actual': [{}], 'errors': []}), \
                patch('services.workbench.native_generated.native_public_context', return_value={}):
            rendered, _, report = render_native_generated({'spec_snapshot': {}},
                [{'candidate': {'public': node}}], record, structure, raw)
        paragraphs = [p.text for p in Document(BytesIO(rendered)).paragraphs]
        self.assertEqual(paragraphs, ['17．判断新的说法。', '（1）新的判断命题。（A.正确 / B.错误）'])
        self.assertEqual(report['native_boolean_presentation']['compositions'][0]['source_selector'], 'q17_1/prompt/0')
        self.assertEqual(len(node['options']), 2)
        extra = deepcopy(node); extra['prompt'].append({'type': 'text', 'text': '额外公开内容'})
        from services.reference_layout.native_render import render_native_public
        with self.assertRaisesRegex(ValueError, 'PUBLIC_CONTENT_UNMAPPED'):
            render_native_public(raw, structure, manifest, [extra], question_aliases=record['question_aliases'],
                selector_aliases=aliases, numbering_roles=numbering, semantic_components=components)


    def test_same_component_contract_preserves_main13_and_table_cell_subquestion(self):
        raw, structure, manifest, numbering, components, node, aliases = self.fixture()
        raw = source('13．判断下列说法。', '（1）旧判断题。')
        structure['sections'][0]['questions'][0]['number_label'] = '13'
        manifest = compile_native_manifest(raw, structure, manifest['entries'])
        owner = structure['sections'][0]['questions'][0]
        numbering['q17/prompt/0'] = compile_numbering_role('13．判断下列说法。', 'q17', {'q17': owner})
        components['q17/prompt/0']['numbering_role'] = numbering['q17/prompt/0']
        components['q17_1/prompt/0']['role'] = 'table_cell'
        from services.reference_layout.native_render import render_native_public
        rendered = render_native_public(raw, structure, manifest, [node],
            question_aliases={'q17': 'generated', 'q17_1': 'generated'}, selector_aliases=aliases,
            numbering_roles=numbering, semantic_components=components)
        self.assertEqual([p.text for p in Document(BytesIO(rendered)).paragraphs],
            ['13．判断新的说法。', '（1）新的判断命题。（A.正确 / B.错误）'])

    def test_ambiguous_missing_and_foreign_leaf_proof_rejected(self):
        _, _, _, _, components, node, aliases = self.fixture()
        for mutation in ('ambiguous', 'missing', 'foreign'):
            changed = deepcopy(components)
            if mutation == 'ambiguous':
                changed['q17/prompt/0'].update(role='question_stem')
                changed['q17/prompt/0']['numbering_role']['role'] = 'main'
            elif mutation == 'missing': changed.pop('q17_1/prompt/0')
            else: changed['q17_1/prompt/0']['label_owner_id'] = 'q17'
            with self.assertRaisesRegex(ValueError, 'AMBIGUOUS|COVERAGE_INVALID'):
                compose_boolean_options([node], public_atoms([node]), aliases, changed)
