"""Regression evidence for independent F2/F3/F4/F5 findings."""
import copy
import json
from pathlib import Path
from unittest import TestCase
from jsonschema import Draft202012Validator, ValidationError
from tests.test_draft_native_bridge import content, scoring
from tests.test_draft_layout_profile import _landscape_two_column_docx
from services.draft_first.native_bridge import draft_content_to_native
from services.draft_first.native_contract import validate_draft_native
from services.draft_first.layout_profile import build_layout_preferences, extract_layout_profile


class Repairs(TestCase):
    def test_real_content_context_and_space_are_not_silent_losses(self):
        file = Path('acceptance-runs/draft-reference-layout-independent-20261101/live-paper.json')
        data = json.loads(file.read_text())
        projection = {}
        questions, issues = draft_content_to_native(data['content'], data['scoring'], projection=projection)
        self.assertEqual(issues, [])
        texts = list(projection['public_context'].values())
        materials = {n['node_id'] for n in data['content']['nodes'] if n['kind'] == 'shared_material'}
        paragraphs = [n for n in data['content']['nodes'] if n['parent_id'] in materials]
        self.assertEqual(len(paragraphs), 8)
        self.assertTrue(all(n['text'] in texts for n in paragraphs))
        self.assertEqual(next(q for q in questions if q['local_id'] == 'q20')['answer_space_lines'], 24)
        self.assertTrue(draft_content_to_native(data['content'], data['scoring'])[1])

    def test_unscored_uses_null_and_separate_contract(self):
        questions, issues = draft_content_to_native(content())
        self.assertEqual(issues, [])
        validate_draft_native(questions)
        self.assertIsNone(questions[0]['children'][0]['score_x100'])
        old = json.loads(Path('contracts/public-question.schema.json').read_text())
        with self.assertRaises(ValidationError):
            Draft202012Validator(old).validate(questions[0])
        bad = copy.deepcopy(questions)
        bad[0]['children'][0]['score_x100'] = 0
        with self.assertRaises(ValidationError):
            validate_draft_native(bad)

    def test_source_failure_and_explicit_choice_are_distinct(self):
        for state in ('UNKNOWN', 'UNSUPPORTED', 'READ_FAILED'):
            prefs = build_layout_preferences({'template_id': 't'}, source_refs={'read_status': state})
            self.assertEqual(prefs['layout_status'], state)
            self.assertIsNone(prefs['paper_size'])
        self.assertEqual(build_layout_preferences({}, standard_selected=True)['layout_status'], 'STANDARD_SELECTED')

    def test_hash_is_stable_across_extraction_events(self):
        raw = _landscape_two_column_docx()
        a = extract_layout_profile(raw, {'template_id': 't'}, extracted_at='a')
        b = extract_layout_profile(raw, {'template_id': 't'}, extracted_at='b')
        self.assertEqual(a['layout_hash'], b['layout_hash'])

    def test_image_context_retains_asset_and_parent(self):
        raw = content()
        raw['nodes'].append({'node_id': 'image', 'kind': 'image', 'parent_id': 's1',
            'order': 9, 'text': '', 'asset': {'asset_id': 'asset', 'alt_text': '图'}, 'source_refs': []})
        projection = {}
        _, issues = draft_content_to_native(raw, scoring(), projection=projection)
        self.assertEqual(issues, [])
        self.assertEqual(projection['public_assets']['context/image/asset']['asset_id'], 'asset')
        self.assertEqual(projection['context_nodes'][0]['parent_id'], 's1')

    def test_final_export_cannot_silently_use_blank_document(self):
        from services.draft_first.artifact_worker import _docx
        from services.draft_first.layout_admission import assert_standard_final
        spec = {'layout_preferences': {'source': 'reference_major_layout_v1', 'layout_status': 'READY'}}
        with self.assertRaisesRegex(ValueError, '绑定'):
            _docx('student_docx', {'spec': spec}, None, True)
        assert_standard_final({'layout_preferences': {'source': 'standard_draft_v1'}})

    def test_claimed_binding_hash_without_compiled_record_cannot_export_reference(self):
        from services.draft_first.artifact_worker import _docx
        data={'spec':{'layout_preferences':{'source':'reference_major_layout_v1','layout_status':'READY','binding_hash':'claimed'}}}
        with self.assertRaisesRegex(ValueError,'实际内容绑定'):
            _docx('student_docx',data,None,True)
