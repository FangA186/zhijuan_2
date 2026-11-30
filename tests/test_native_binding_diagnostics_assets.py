"""Source-ID-only choice and displayed-image ratio feedback."""
from io import BytesIO
from unittest import TestCase
import json
from docx import Document
from docx.shared import Inches
from PIL import Image
from services.workbench.native_binding_diagnostics_assets import choice_and_image_diagnostics
from services.reference_layout.native_manifest import native_source_inventory


class ChoiceRatioDiagnosticsTests(TestCase):
    def fixture(self):
        image=BytesIO();Image.new('RGB',(20,40),'white').save(image,'PNG');image.seek(0)
        document=Document();document.add_picture(image,width=Inches(1),height=Inches(2))
        output=BytesIO();document.save(output);source=output.getvalue()
        rid=native_source_inventory(source)['paragraphs'][0]['image_relationship_ids'][0]
        structure={'sections':[{'questions':[{'id':'q1','kind':'single_choice','children':[]},
            {'id':'q2','kind':'short_answer','children':[]}]}]}
        proposal={'bindings':[{'paragraph_id':'xml-p1','selectors':[None,None],
            'images':{rid:'q1/prompt/0'}}], 'asset_semantics':{'q1/prompt/0':{
            'diagram_kind':'scientific','diagram_shape':{'aspect_ratio':1.2}}}}
        return source,structure,proposal,rid

    def test_wrong_ratio_gets_exact_source_display_frame_not_pixel_ratio(self):
        source,structure,proposal,rid=self.fixture()
        rows=choice_and_image_diagnostics(source,structure,proposal)
        ratio=next(row for row in rows if row['code']=='NATIVE_SCIENTIFIC_DISPLAY_RATIO_CHANGED')
        self.assertEqual(ratio['relationship_id'],rid);self.assertEqual(ratio['expected_display_aspect_ratio'],.5)
        self.assertEqual(ratio['candidate_aspect_ratio'],1.2)
        proposal['asset_semantics']['q1/prompt/0']['diagram_shape']['aspect_ratio']=.5
        self.assertFalse(any(row['code']=='NATIVE_SCIENTIFIC_DISPLAY_RATIO_CHANGED'
            for row in choice_and_image_diagnostics(source,structure,proposal)))

    def test_compound_unknown_and_nonchoice_owner_paths_are_not_reported_as_valid_options(self):
        source,structure,proposal,_=self.fixture()
        proposal['bindings'][0]['selectors']=['q1/option/ABCD/0','q2/option/A/0']
        rows=choice_and_image_diagnostics(source,structure,proposal)
        self.assertTrue(any(row.get('candidate_compound_id')=='ABCD' for row in rows))
        owner=next(row for row in rows if row['code']=='NATIVE_INITIAL_CHOICE_OWNER_INVALID')
        self.assertEqual(owner['frozen_owner'],'q2');self.assertTrue(owner['use_prompt_not_option'])
        self.assertTrue(any(row['code']=='NATIVE_INITIAL_CHOICE_COVERAGE_REQUIRED' for row in rows))
        proposal['bindings'][0]['selectors']=['q1/option/PRIVATE_SENTINEL/0',None]
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(choice_and_image_diagnostics(source,structure,proposal)))

    def test_actual_lowercase_consecutive_choices_are_retained_and_mixed_case_rejected(self):
        source,structure,proposal,_=self.fixture()
        proposal['bindings'][0]['selectors']=['q1/option/a/0','q1/option/b/0']
        self.assertFalse(any(row['code'].startswith('NATIVE_INITIAL_CHOICE')
            for row in choice_and_image_diagnostics(source,structure,proposal)))
        proposal['bindings'][0]['selectors'][1]='q1/option/B/0'
        self.assertTrue(any(row['code']=='NATIVE_INITIAL_CHOICE_COVERAGE_REQUIRED'
            for row in choice_and_image_diagnostics(source,structure,proposal)))
