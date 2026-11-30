"""Disjoint components for source parents sharing one frozen material group."""
from copy import deepcopy
from io import BytesIO
import unittest

from docx import Document

from services.reference_layout.native_components import component_projection, remap_public_atoms
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public
from services.workbench.native_effective_slot import project_frozen_slot
from services.workbench.native_requirements import content_requirements
from services.exam.student_generation_input import author_slot, component_shape_matches
from services.exam.student_generation_skeleton import apply_shape
from tests.test_native_public_renderer import question, source


class NativeGroupProjectionTests(unittest.TestCase):
    def fixture(self):
        raw = source('17．旧材料甲', '旧材料续甲', '20．旧材料乙', '旧材料续乙', '旧材料末乙')
        selectors = ['q17/prompt/0', 'q17/prompt/1', 'q20/prompt/0', 'q20/prompt/1', 'q20/prompt/2']
        bindings = [{'paragraph_id': f'xml-p{i}', 'action': 'replace', 'selectors': [selector]}
            for i, selector in enumerate(selectors, 1)]
        structure = {'sections': [{'questions': [
            {'id': 'q17', 'number_label': '17', 'children': []},
            {'id': 'q20', 'number_label': '20', 'children': []}]}]}
        manifest = compile_native_manifest(raw, structure, bindings)
        native = {'manifest': manifest, 'question_slots': {'q17': 'mg', 'q20': 'mg'}}
        return raw, structure, native

    def test_projection_preserves_all_five_components_and_frozen_input(self):
        _, _, native = self.fixture()
        legacy = content_requirements(native['manifest'], native['question_slots'], project_components=False)['mg']
        slot = {'kind': 'material_group', 'material_group_id': 'mg',
            'native_content_requirements': legacy, 'child_slots': [], 'answer_space_lines': 0}
        before = deepcopy(slot)
        derived = project_frozen_slot(slot, native)
        self.assertEqual(slot, before)
        clean = author_slot(derived)
        self.assertEqual([r['component_path'] for r in clean['native_content_requirements']],
            ['prompt/0', 'prompt/1', 'prompt/2', 'prompt/3', 'prompt/4'])
        public = question(); apply_shape(public, clean)
        self.assertEqual(len(public['prompt']), 5)
        self.assertTrue(component_shape_matches(public, clean))
        broken = deepcopy(slot); broken['native_content_requirements'].pop()
        with self.assertRaisesRegex(ValueError, 'REQUIREMENTS_CHANGED'):
            project_frozen_slot(broken, native)

    def test_same_group_render_is_bijective_and_keeps_each_source_number(self):
        raw, structure, native = self.fixture()
        projection = component_projection(native['manifest'], native['question_slots'])
        shuffled = deepcopy(native['manifest']); shuffled['entries'].reverse()
        self.assertEqual(component_projection(shuffled, native['question_slots']), projection)
        aliases = {source: 'q12/' + path for source, (_, path) in projection.items()}
        public = question(); public['local_id'] = 'q12'
        public['prompt'] = [{'type': 'text', 'text': '新材料' + str(i)} for i in range(5)]
        rendered = render_native_public(raw, structure, native['manifest'], [public],
            question_aliases={'q17': 'q12', 'q20': 'q12'}, selector_aliases=aliases)
        self.assertEqual([p.text for p in Document(BytesIO(rendered)).paragraphs],
            ['17．新材料0', '新材料1', '20．新材料2', '新材料3', '新材料4'])
        broken = deepcopy(aliases); broken['q20/prompt/0'] = 'q12/prompt/0'
        with self.assertRaisesRegex(ValueError, 'NOT_BIJECTIVE'):
            render_native_public(raw, structure, native['manifest'], [public],
                question_aliases={'q17': 'q12', 'q20': 'q12'}, selector_aliases=broken)

    def test_merged_parent_answer_space_counts_all_source_owners(self):
        raw = source('17．旧甲', '', '20．旧乙', '')
        structure = {'sections': [{'questions': [
            {'id': 'a', 'number_label': '17'}, {'id': 'b', 'number_label': '20'}]}]}
        bindings = [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['a/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'blank', 'selectors': [], 'answer_space_for': 'a'},
            {'paragraph_id': 'xml-p3', 'action': 'replace', 'selectors': ['b/prompt/0']},
            {'paragraph_id': 'xml-p4', 'action': 'blank', 'selectors': [], 'answer_space_for': 'b'}]
        manifest = compile_native_manifest(raw, structure, bindings)
        projection = component_projection(manifest, {'a': 'mg', 'b': 'mg'})
        public = question(); public.update(local_id='generated', answer_space_lines=2,
            prompt=[{'type': 'text', 'text': '新甲'}, {'type': 'text', 'text': '新乙'}])
        rendered = render_native_public(raw, structure, manifest, [public],
            question_aliases={'a': 'generated', 'b': 'generated'},
            selector_aliases={key: 'generated/' + path for key, (_, path) in projection.items()})
        self.assertEqual([p.text for p in Document(BytesIO(rendered)).paragraphs],
            ['17．新甲', '', '20．新乙', ''])

    def test_assets_table_indices_and_semantics_offset_without_loss(self):
        manifest = {'entries': [
            {'paragraph_id': 'xml-p1', 'selectors': ['a/prompt/0/header/0', 'a/prompt/0/cell/0/0'], 'images': {'r1': 'a/prompt/1'}},
            {'paragraph_id': 'xml-p2', 'selectors': ['b/prompt/0'], 'images': {'r2': 'b/prompt/1'}}]}
        slots = {'a': 'mg', 'b': 'mg'}
        projection = component_projection(manifest, slots)
        self.assertEqual(projection['a/prompt/1'], ('mg', 'prompt/1'))
        self.assertEqual(projection['b/prompt/0'], ('mg', 'prompt/2'))
        self.assertEqual(projection['b/prompt/1'], ('mg', 'prompt/3'))
        requirements = content_requirements(manifest, slots,
            {'b/prompt/1': {'diagram_kind': 'pinyin'}})['mg']
        self.assertEqual(len(requirements), 5)
        self.assertEqual(requirements[-1]['component_path'], 'prompt/3')
        self.assertEqual(requirements[-1]['diagram_kind'], 'pinyin')
        alias = {key: 'generated/' + path for key, (_, path) in projection.items()}
        atoms = {target: ('asset' if source.endswith('/1') else 'text', source)
            for source, target in alias.items()}
        mapped, _ = remap_public_atoms(atoms, manifest, {'a': 'generated', 'b': 'generated'}, alias)
        self.assertEqual(set(mapped), set(projection))
        self.assertEqual(mapped['b/prompt/1'], ('asset', 'b/prompt/1'))
        with self.assertRaises(ValueError):
            component_projection(manifest, {'a': 'section:slot:1', 'b': 'section:slot:1'})
