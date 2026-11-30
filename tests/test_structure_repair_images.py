"""Source-derived mixed stem scope and bounded new image semantics."""
from copy import deepcopy
from io import BytesIO
import unittest
from docx import Document
from PIL import Image
from services.workbench.structure_repair_scope import image_stem_scope
from services.workbench.structure_repair_images import validate_image_delta


class RepairImageScopeTests(unittest.TestCase):
    def fixture(self):
        pic = BytesIO(); Image.new('RGB', (10, 10), 'white').save(pic, format='PNG'); pic.seek(0)
        doc = Document(); doc.add_paragraph('5. Synthetic prompt')
        mixed = doc.add_paragraph('Synthetic stem'); mixed.add_run().add_picture(pic)
        doc.add_paragraph('6. Next question')
        output = BytesIO(); doc.save(output)
        structure = {'sections': [{'questions': [{'id': 'owner', 'number_label': '5',
            'kind': 'pinyin_fill', 'children': []}]}]}
        proposal = {'bindings': [{'paragraph_id': 'xml-p1', 'action': 'replace',
            'selectors': ['owner/prompt/0'], 'images': {}}, {'paragraph_id': 'xml-p2',
            'action': 'blank', 'selectors': [None, None], 'images': {}, 'answer_space_for': 'owner'}]}
        return output.getvalue(), structure, proposal

    def test_exact_source_label_and_binding_agree_for_mixed_stem(self):
        source, structure, proposal = self.fixture()
        scope = image_stem_scope(source, structure, proposal)
        self.assertEqual(scope['xml-p2']['owner'], 'owner')
        self.assertTrue(any(scope['xml-p2']['text_part_nonempty']))
        self.assertEqual(len(scope['xml-p2']['relationship_ids']), 1)
        proposal['bindings'][1]['answer_space_for'] = 'other'
        with self.assertRaises(ValueError): image_stem_scope(source, structure, proposal)

    def test_only_proven_image_deltas_with_blank_items_are_allowed(self):
        source, structure, proposal = self.fixture()
        scope = image_stem_scope(source, structure, proposal)
        rid = scope['xml-p2']['relationship_ids'][0]
        before = {'bindings': deepcopy(proposal['bindings']), 'asset_semantics': []}
        for entry in before['bindings']:
            entry['images'] = []
        after = deepcopy(before)
        after['bindings'][1].update(action='replace', answer_space_for=None,
            selectors=['owner/prompt/1', None], images=[{'relationship_id': rid, 'selector': 'owner/prompt/2'}])
        after['asset_semantics'] = [{'selector': 'owner/prompt/2', 'diagram_kind': 'pinyin',
            'diagram_shape': {'syllable_count': 2, 'blank_count': 1}}]
        valid = deepcopy(after); validate_image_delta(before, valid, scope)
        self.assertEqual(valid, before)
        for mutate in ('blank_count', 'relationship', 'text', 'answer_space'):
            bad = deepcopy(after)
            if mutate == 'blank_count': bad['asset_semantics'][0]['diagram_shape']['blank_count'] = 0
            if mutate == 'relationship': bad['bindings'][1]['images'][0]['relationship_id'] = 'invented'
            if mutate == 'text': bad['bindings'][1]['selectors'][0] = None
            if mutate == 'answer_space': bad['bindings'][1]['answer_space_for'] = 'owner'
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                validate_image_delta(before, bad, scope)

    def test_repeated_answer_number_in_later_source_section_does_not_confuse_scope(self):
        source, structure, proposal = self.fixture()
        doc = Document(BytesIO(source)); doc.add_section(); doc.add_paragraph('5. Synthetic answer section')
        output = BytesIO(); doc.save(output)
        scope = image_stem_scope(output.getvalue(), structure, proposal)
        self.assertEqual(scope['xml-p2']['owner'], 'owner')
        self.assertEqual(scope['xml-p2']['preceding_question_paragraph'], 'xml-p1')

    def test_unique_retained_excluded_source_boundary_can_repair_missing_section_id(self):
        from services.workbench.structure_repair_scope import missing_section_anchor
        source, _, proposal = self.fixture()
        doc = Document(BytesIO(source)); doc.add_section(); doc.add_paragraph('Synthetic excluded content')
        output = BytesIO(); doc.save(output)
        proposal['bindings'].append({'paragraph_id': 'xml-p5', 'action': 'exclude',
            'selectors': [], 'images': {}})
        self.assertEqual(missing_section_anchor(output.getvalue(), proposal), 'xml-p4')
        proposal['bindings'][-1]['action'] = 'replace'
        self.assertIsNone(missing_section_anchor(output.getvalue(), proposal))

    def test_existing_replace_stem_missing_images_has_source_bounded_scope(self):
        source, structure, proposal = self.fixture()
        entry = proposal['bindings'][1]
        entry.update(action='replace', answer_space_for=None, selectors=['owner/prompt/1', None])
        scope = image_stem_scope(source, structure, proposal)
        self.assertEqual(scope['xml-p2']['owner'], 'owner')
        for selectors in (['other/prompt/1', None], [None, None]):
            entry['selectors'] = selectors
            with self.assertRaises(ValueError): image_stem_scope(source, structure, proposal)

    def test_existing_image_semantics_cannot_be_overwritten_during_added_image_repair(self):
        source, structure, proposal = self.fixture()
        scope = image_stem_scope(source, structure, proposal)
        rid = scope['xml-p2']['relationship_ids'][0]
        before = {'bindings': deepcopy(proposal['bindings']), 'asset_semantics': [
            {'selector': 'other/prompt/0', 'diagram_kind': 'dialogue',
                'diagram_shape': {'speaker_count': 2}}]}
        for entry in before['bindings']: entry['images'] = []
        after = deepcopy(before)
        after['bindings'][1].update(action='replace', answer_space_for=None,
            selectors=['owner/prompt/0', None], images=[{'relationship_id': rid, 'selector': 'owner/prompt/1'}])
        after['asset_semantics'].append({'selector': 'owner/prompt/1', 'diagram_kind': 'pinyin',
            'diagram_shape': {'syllable_count': 1, 'blank_count': 1}})
        valid = deepcopy(after); validate_image_delta(before, valid, scope)
        self.assertEqual(valid, before)
        after['asset_semantics'][0]['diagram_shape']['speaker_count'] = 3
        with self.assertRaises(ValueError): validate_image_delta(before, after, scope)
