"""Isolated fixtures test interfaces, not Hermes generation or admission status."""
import copy
import io
import unittest
from zipfile import ZipFile

import jsonschema

from tools.reference_layout_integration.native_probe_contract import bind_public,public_questions
from tools.reference_layout_integration.native_probe_core import render_native_probe
from tools.reference_layout_integration.native_probe_fixture import bundle,service_case
from tools.reference_layout_integration.native_probe_services import run_service_cases


class NativeProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=bundle()

    def setUp(self):
        self.data=copy.deepcopy(self.fixture)

    def bind(self):
        return bind_public(self.data['structure'],self.data['bindings'],
                           self.data['public_projection'],self.data['public_assets'])

    def test_public_fixture_returns_real_docx_and_review_not_production_pass(self):
        artifacts,report=render_native_probe(**self.data)
        self.assertEqual(report['status'],'REVIEW')
        self.assertFalse(report['accepted'])
        self.assertIsNone(report['locked_version'])
        self.assertEqual(report['pdf_execution'],'NOT_EXECUTED')
        self.assertEqual(len(artifacts),1)
        self.assertEqual(len(artifacts[0]),4)
        with ZipFile(io.BytesIO(artifacts[0][3])) as package:
            media=[name for name in package.namelist() if name.startswith('word/media/')]
            self.assertEqual(len(media),6)
            self.assertNotIn('答案解析',package.read('word/document.xml').decode())
            self.assertFalse(any('comment' in name.lower() for name in package.namelist()))

    def test_actual_existing_functions_show_three_contract_gaps_and_admission_gates(self):
        result=run_service_cases(self.data)
        self.assertTrue(result['public_text_mapping']['private_independent'])
        self.assertFalse(result['public_table_mapping']['returned'])
        self.assertFalse(result['public_asset_mapping']['returned'])
        self.assertEqual(result['actual_source_reuse']['fit_report']['issues'][0]['code'],'DOCX_UNSUPPORTED_OBJECTS')
        self.assertEqual(result['renderer_draft_gate']['fit_report']['issues'][0]['code'],'LAYOUT_NOT_LOCKED')
        self.assertFalse(result['generated_artifacts_no_completed_job']['returned'])
        self.assertTrue(result['native_payload_as_public_schema']['errors'])
        self.assertTrue(result['legacy_renderer_content_as_native_schema']['errors'])

    def test_teacher_answer_or_private_envelopes_are_not_student_input(self):
        for key in ['teacher_answers','private','rows']:
            candidate=copy.deepcopy(self.data['public_projection'])
            candidate[key]={}
            with self.assertRaisesRegex(ValueError,'PUBLIC_PROJECTION_ONLY'):
                public_questions(candidate)
        self.data['public_projection']['questions'][0]['private']={}
        with self.assertRaises(jsonschema.ValidationError):
            self.bind()

    def test_unknown_or_missing_native_text_anchor_rejected(self):
        for key in ['unknown-slot','b000']:
            changed=copy.deepcopy(self.data['bindings'])
            if key=='b000':
                del changed['text'][key]
            else:
                changed['text'][key]=changed['text']['b000']
            with self.assertRaisesRegex(ValueError,'NATIVE_SLOT_SET_MISMATCH'):
                bind_public(self.data['structure'],changed,self.data['public_projection'],self.data['public_assets'])

    def test_unknown_native_image_anchor_rejected(self):
        self.data['bindings']['images']['unknown-image']={}
        with self.assertRaisesRegex(ValueError,'NATIVE_IMAGE_SLOT_SET_MISMATCH'):
            self.bind()

    def test_missing_corrupt_or_unbound_public_asset_rejected(self):
        identifier=next(iter(self.data['public_assets']))
        original=copy.deepcopy(self.data)
        del self.data['public_assets'][identifier]
        with self.assertRaisesRegex(ValueError,'PUBLIC_ASSET_MISSING'):
            self.bind()
        self.data=copy.deepcopy(original)
        self.data['public_assets'][identifier]['data']+=b'corrupt'
        with self.assertRaisesRegex(ValueError,'PUBLIC_ASSET_HASH_MISMATCH'):
            self.bind()
        self.data=original
        self.data['public_assets']['unbound']=copy.deepcopy(self.data['public_assets'][identifier])
        with self.assertRaisesRegex(ValueError,'UNBOUND_PUBLIC_ASSET'):
            self.bind()

    def test_changed_source_or_structure_rejected(self):
        self.data['source_docx']+=b'changed'
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH_MISMATCH'):
            render_native_probe(**self.data)
        self.data=copy.deepcopy(self.fixture)
        self.data['structure']['boundary']+=1
        with self.assertRaisesRegex(ValueError,'SOURCE_STRUCTURE_MISMATCH'):
            render_native_probe(**self.data)

    def test_private_selector_and_unmapped_extra_public_fragment_rejected(self):
        self.data['bindings']['text']['b000'][0]['private_path']='answers'
        with self.assertRaisesRegex(ValueError,'UNKNOWN_SELECTOR_FIELD'):
            self.bind()
        self.data=copy.deepcopy(self.fixture)
        self.data['public_projection']['questions'][0]['prompt'].append({'type':'text','text':'unmapped clause'})
        with self.assertRaisesRegex(ValueError,'UNBOUND_PUBLIC_BLOCK'):
            self.bind()

    def test_explicit_option_block_selector_is_public_only(self):
        question=self.data['public_projection']['questions'][0]
        text='新项'
        question['kind']='single_choice'
        question['options']=[{'id':key,'content':[{'type':'text','text':text}]} for key in ['A','B']]
        first=self.data['bindings']['text']['b000'][0]
        second=self.data['bindings']['text']['b001'][0]
        first.update(option_id='A',block_index=0)
        second.update(option_id='B',block_index=0)
        # The original prompt fragments are now unbound: never silently drop them.
        with self.assertRaisesRegex(ValueError,'UNBOUND_PUBLIC_BLOCK'):
            self.bind()
        question['prompt']=question['prompt'][2:]
        for selectors in self.data['bindings']['text'].values():
            for selector in selectors:
                if selector['question_id']==question['local_id'] and 'option_id' not in selector:
                    selector['block_index']-=2
        slots,_=self.bind()
        self.assertEqual(slots['b000'],['新项'])

    def test_explicit_table_cell_mapping_and_unmapped_cells_fail_closed(self):
        question=self.data['public_projection']['questions'][0]
        question['prompt']=[{'type':'table','headers':['新表'],'rows':[['新值']]}]+question['prompt'][2:]
        for selectors in self.data['bindings']['text'].values():
            for selector in selectors:
                if selector['question_id']==question['local_id'] and selector['block_index']>=2:
                    selector['block_index']-=1
        self.data['bindings']['text']['b000']=[{'question_id':question['local_id'],'block_index':0,'cell':[0,0]}]
        self.data['bindings']['text']['b001']=[{'question_id':question['local_id'],'block_index':0,'header':0}]
        slots,_=self.bind()
        self.assertEqual(slots['b000'],['新值'])
        question['prompt'][0]['rows'].append(['未绑定新行'])
        with self.assertRaisesRegex(ValueError,'UNBOUND_PUBLIC_TABLE_CELL'):
            self.bind()

    def test_unbound_answer_space_request_rejected(self):
        self.data['public_projection']['questions'][0]['answer_space_lines']=3
        with self.assertRaisesRegex(ValueError,'ANSWER_SPACE_MAPPING_UNSUPPORTED'):
            self.bind()


if __name__=='__main__':
    unittest.main()
