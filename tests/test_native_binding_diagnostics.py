"""Rejected-binding feedback stays bounded, source-ID-only and never mutates output."""
from copy import deepcopy
from unittest import TestCase
import json
from services.workbench.native_binding_diagnostics import binding_diagnostics
from services.workbench.native_proposal import strict_proposal
from tests.test_native_circled_selectors import fixture
from tests.test_native_public_renderer import source


class NativeBindingDiagnosticsTests(TestCase):
    def candidate(self):
        raw, structure, manifest, roles = fixture()
        payload = strict_proposal({'bindings': manifest['entries'], 'asset_semantics': {}})
        payload['component_roles'] = deepcopy(roles)
        return raw, structure, payload

    def test_valid_circled_components_do_not_get_false_whole_part_label_errors(self):
        raw, structure, payload = self.candidate(); before = deepcopy(payload)
        result = binding_diagnostics(raw, structure, payload)
        self.assertEqual(result['failure_count'], 0)
        self.assertTrue(result['diagnostic_only']); self.assertFalse(result['adopted'])
        self.assertEqual(payload, before)

    def test_backtick_cross_owner_options_report_only_trusted_owner_ids_and_source_marks(self):
        raw, structure, payload = self.candidate()
        bad = [f'q{i}`/option/{letter}/0' for i,letter in enumerate('ABC',1)]
        payload['bindings'][0]['selectors'] = [bad]
        for role, selector in zip(payload['component_roles'],bad): role['selector'] = selector
        result = binding_diagnostics(raw, structure, payload)
        composite = next(row for row in result['failures'] if row['code']=='NATIVE_COMPOSITE_SELECTOR_INVALID')
        self.assertEqual(composite['allowed_owners'], ['q1','q2','q3'])
        self.assertEqual(composite['source_circled_labels'], ['①','②','③'])
        self.assertTrue(composite['contains_backtick'])
        self.assertNotIn('旧甲', json.dumps(result,ensure_ascii=False))

    def test_limit_unknown_owner_privacy_and_label_seat_context(self):
        raw, structure, payload = self.candidate()
        payload['bindings'][0]['selectors'] = ['PRIVATE_SENTINEL/prompt/0']
        payload['component_roles'] = []
        result = binding_diagnostics(raw, structure, payload,limit=1)
        self.assertEqual(len(result['failures']),1); self.assertTrue(result['truncated'])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(result))
        payload['bindings'][0]['selectors'] = ['q1/prompt/0']
        payload['component_roles'] = [{'selector':'q1/prompt/0','role':'question_heading','label_owner_id':None}]
        result = binding_diagnostics(source('座号：'),structure,payload)
        self.assertTrue(any(row['code']=='NATIVE_SYSTEM_SEAT_LABEL_ASSIGNED_TO_QUESTION' for row in result['failures']))

    def test_sparse_indices_and_duplicate_roles_are_explicit(self):
        raw,structure,payload=self.candidate()
        payload['bindings'][0]['selectors']=['q1/prompt/99']
        role={'selector':'q1/prompt/99','role':'question_stem','label_owner_id':None}
        payload['component_roles']=[role,deepcopy(role)]
        result=binding_diagnostics(raw,structure,payload)
        codes={row['code'] for row in result['failures']}
        self.assertIn('NATIVE_SEMANTIC_ROLE_DUPLICATE',codes)
        self.assertIn('NATIVE_PUBLIC_ATOM_INDEX_GAP',codes)

    def test_parent_coverage_word_numbering_hint_does_not_invent_raw_prefix(self):
        from io import BytesIO
        from docx import Document
        from lxml import etree as ET
        from services.reference_layout.native_model import q
        raw, structure, payload = self.candidate()
        children = structure['sections'][0]['questions']
        structure['sections'][0]['questions'] = [{'id':'q17','kind':'material_group','number_label':'17',
            'score_x100':300,'material_group_id':'mat17','children':children}]
        structure['material_groups'] = [{'id':'mat17','question_ids':['q1','q2','q3'],'source_pages':[1]}]
        document=Document(); paragraph=document.add_paragraph('synthetic shared heading')
        numbering=ET.SubElement(paragraph._p.get_or_add_pPr(),q('numPr'))
        ET.SubElement(numbering,q('numId'),{q('val'):'1'})
        document.add_paragraph('①first question  ②second question  ③third question')
        output=BytesIO();document.save(output)
        payload['bindings'][0]['paragraph_id']='xml-p2'
        payload['bindings'].insert(0,{'paragraph_id':'xml-p1','action':'replace','selectors':['mat17/prompt/0'],'images':[]})
        payload['component_roles'].append({'selector':'mat17/prompt/0','role':'passage','label_owner_id':None})
        result=binding_diagnostics(output.getvalue(),structure,payload)
        hint=next(row for row in result['failures'] if row['code']=='NATIVE_PARENT_HEADING_WORD_NUMBERING_PRESENT')
        self.assertEqual(hint['paragraph_id'],'xml-p1');self.assertEqual(hint['allowed_owners'],['q17'])
        self.assertIsNone(hint['label_owner_id']);self.assertTrue(hint['preserve_source_numPr'])
        self.assertTrue(hint['body_only_required'])

    def test_label_only_adjacent_image_is_structural_not_fabricated_text_option(self):
        from io import BytesIO
        from docx import Document
        from PIL import Image
        from services.reference_layout.native_manifest import native_source_inventory
        image=BytesIO();Image.new('RGB',(12,12),'white').save(image,'PNG');image.seek(0)
        document=Document();paragraph=document.add_paragraph('A. ');paragraph.add_run().add_picture(image)
        output=BytesIO();document.save(output)
        _,structure,_=self.candidate();structure['sections'][0]['questions'][0]['kind']='single_choice'
        rid=native_source_inventory(output.getvalue())['paragraphs'][0]['image_relationship_ids'][0]
        payload={'bindings':[{'paragraph_id':'xml-p1','action':'replace','selectors':['q1/option/A/0',None],
            'images':[{'relationship_id':rid,'selector':'q1/option/A/1'}]}], 'asset_semantics':[],
            'component_roles':[{'selector':'q1/option/A/0','role':'option','label_owner_id':None},
                               {'selector':'q1/option/A/1','role':'diagram','label_owner_id':None}]}
        result=binding_diagnostics(output.getvalue(),structure,payload)
        hint=next(row for row in result['failures'] if row['code']=='NATIVE_SOURCE_FIXED_OPTION_LABEL_BINDING_REQUIRED')
        self.assertEqual(hint['source_option_id'],'A');self.assertIsNone(hint['required_text_selector'])
        self.assertEqual(hint['required_image_path'],'option/A/0')
        self.assertEqual(hint['image_relationship_id'],rid)
