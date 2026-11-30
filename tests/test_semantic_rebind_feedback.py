"""Original rejected metadata is frozen; bounded repairs still pass all guards."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import hashlib
import json

from services.reference_layout.native_manifest import digest
from services.reference_layout.native_semantic_roles import owner_role_contract
from services.workbench.native_proposal import strict_proposal
from services.workbench.native_semantic_compiler import compile_semantic_rebind
from services.workbench.semantic_rebind_feedback import freeze_rejected_feedback, validate_bounded_repair, validate_feedback
from tests.test_native_semantics_v2 import fixture


class SemanticRebindFeedbackTests(TestCase):
    def setUp(self):
        from services.workbench.native_template_workflow import compile_proposal, freeze_native
        raw, structure, manifest, roles = fixture()
        structure.update(template_id='template', version=1)
        self.bundle = {'assets': [{'role': 'original', 'filename': 'source.docx', 'storage_key': 'source',
                                 'sha256': hashlib.sha256(raw).hexdigest()}]}
        self.store = patch('services.workbench.native_template_workflow.TemplateFileStore',
                           return_value=Mock(read=Mock(return_value=raw)))
        self.store.start(); self.addCleanup(self.store.stop)
        bindings = [{k: v for k, v in e.items() if k != 'node_hash'} for e in manifest['entries']]
        original = deepcopy(bindings)
        for index in range(5): original[index]['selectors'] = [f'q11/prompt/{index}']
        proposal = {'schema_version': 1, 'source_sha256': self.bundle['assets'][0]['sha256'],
                    'bindings': original, 'asset_semantics': {}, 'student_section_id': None}
        native = compile_proposal(self.bundle, structure, proposal)
        frozen = freeze_native(native, structure, self.bundle)
        bad = strict_proposal({**proposal, 'bindings': bindings, 'component_roles': roles})
        # Synthetic sparse slot and illegal question-owned material title, never production output.
        bad['bindings'][3]['selectors'] = ['mg1/prompt/4']
        bad['component_roles'][3]['selector'] = 'mg1/prompt/4'
        bad['component_roles'][4]['role'] = 'material_title'
        self.job = {'job_id': 'new', 'template_id': 'template', 'workbench_session_id': 'session',
                    'workbench_target_version': 5, 'source_revision': 2, 'semantic_frozen': frozen,
                    'semantic_original_structure': structure, 'semantic_original_native': native}
        self.previous = {**deepcopy(self.job), 'job_id': 'old', 'status': 'FAILED', 'semantic_rebind': True,
                         'hermes_run_id': 'run_original', 'run_ids': ['run_original'],
                         'workbench_session_version': 5, 'semantic_proposal': bad}
        self.state = {'run_id': 'run_original', 'model': 'model', 'status': 'completed',
                      'completed': True, 'partial': False, 'interrupted': False, 'output': json.dumps(bad)}
        request = SimpleNamespace(role='template_semantic_rebind', model_id='model')
        self.runtime = SimpleNamespace(require_isolated_profile=lambda: None, _request=lambda *_: request,
            adapter=SimpleNamespace(get_terminal=lambda *_args, **_kwargs: self.state))
        self.feedback = freeze_rejected_feedback(self.previous, self.job, self.bundle, self.runtime)
        self.assertIsNotNone(self.feedback)
        self.good = deepcopy(bad)
        self.good['bindings'][3]['selectors'] = ['mg1/prompt/3']
        self.good['component_roles'][3]['selector'] = 'mg1/prompt/3'
        self.good['component_roles'][4]['role'] = 'question_heading'

    def test_owner_contract_excludes_material_titles_from_question_text_and_images(self):
        contract = owner_role_contract(self.job['semantic_original_structure'], ['mg1', 'q11'])
        self.assertIn('material_title', contract['mg1']['text_roles'])
        self.assertNotIn('material_title', contract['q11']['text_roles'])
        self.assertEqual(contract['q11']['image_roles'], ['diagram'])
        self.assertNotIn('diagram', contract['q11']['text_roles'])

    def test_raw_proposal_and_origin_unchanged_valid_repair_runs_full_compiler(self):
        original = deepcopy(self.previous)
        feedback = self.feedback
        self.assertEqual(feedback['rejected_proposal'], self.previous['semantic_proposal'])
        self.assertEqual(feedback['previous_run_id'], 'run_original')
        issue = feedback['role_diagnostics'][0]
        self.assertEqual(issue['owner_id'], 'q11')
        self.assertNotIn('material_title', issue['allowed_roles'])
        self.assertEqual(feedback['shape_diagnostics']['repair_owner_ids'], ['mg1'])
        validate_feedback(feedback, self.job, 'model')
        validate_bounded_repair(self.good, feedback)
        compiled = compile_semantic_rebind(self.bundle, self.job['semantic_original_structure'],
                                           self.good, self.job['semantic_original_native'])
        self.assertEqual(compiled['semantic_profile']['version'], 2)
        self.assertEqual(self.previous, original)

    def test_changed_context_or_unknown_old_run_never_creates_feedback(self):
        for change in ({'status': 'RECONCILING'}, {'source_revision': 3}, {'run_ids': ['other']},
                       {'workbench_session_id': 'elsewhere'}, {'semantic_frozen': {}}):
            self.assertIsNone(freeze_rejected_feedback({**self.previous, **change}, self.job, self.bundle, self.runtime))
        self.state['model'] = 'different-model'
        self.assertIsNone(freeze_rejected_feedback(self.previous, self.job, self.bundle, self.runtime))
        with self.assertRaisesRegex(ValueError, 'CONTEXT_CHANGED'):
            validate_feedback(self.feedback, {**self.job, 'source_revision': 3}, 'model')
        with self.assertRaisesRegex(ValueError, 'MODEL_CHANGED'):
            validate_feedback(self.feedback, self.job, 'other')

    def test_only_diagnosed_roles_same_part_same_owner_scalar_indices_can_change(self):
        variants = []
        def changed(edit):
            value = deepcopy(self.good); edit(value); variants.append(value)
        changed(lambda p: p['bindings'][3].update(selectors=['mg1/prompt/999999999999999999999']))
        changed(lambda p: p['bindings'][3].update(selectors=['mg1/prompt/3/header/0']))
        changed(lambda p: p['bindings'][3].update(selectors=['q11/prompt/3']))
        changed(lambda p: p['bindings'][0].update(action='exclude'))
        changed(lambda p: p['bindings'][0].update(selectors=['context/title']))
        changed(lambda p: p['component_roles'][0].update(role='question_heading'))
        changed(lambda p: p['component_roles'][4].update(label_owner_id=None))
        changed(lambda p: p['component_roles'].append(deepcopy(p['component_roles'][0])))
        changed(lambda p: p['component_roles'].append({'selector': 'q11/prompt/99', 'role': 'question_stem', 'label_owner_id': None}))
        changed(lambda p: p['bindings'][0].update(selectors=[]))
        for value in variants:
            with self.subTest(value=variants.index(value)), self.assertRaises(ValueError):
                validate_bounded_repair(value, self.feedback)
        for a, b in [(0, 1), (1, 2)]:
            value = deepcopy(self.good)
            value['bindings'][a]['selectors'], value['bindings'][b]['selectors'] = (
                value['bindings'][b]['selectors'], value['bindings'][a]['selectors'])
            with self.assertRaises(ValueError): validate_bounded_repair(value, self.feedback)

    def test_image_relationship_owner_and_shape_are_immutable_along_selector_mapping(self):
        feedback = deepcopy(self.feedback)
        old = feedback['rejected_proposal']
        old['bindings'][0]['images'] = [{'relationship_id': 'rIdImage', 'selector': 'mg1/prompt/5'}]
        old['component_roles'].append({'selector': 'mg1/prompt/5', 'role': 'diagram', 'label_owner_id': None})
        old['asset_semantics'] = [{'selector': 'mg1/prompt/5', 'kind': 'mind_map', 'blank_count': 2}]
        feedback['digest'] = digest({k: v for k, v in feedback.items() if k != 'digest'})
        good = deepcopy(self.good)
        remap = {'mg1/prompt/1': 'mg1/prompt/2', 'mg1/prompt/2': 'mg1/prompt/3', 'mg1/prompt/3': 'mg1/prompt/4'}
        for entry in good['bindings']:
            entry['selectors'] = [remap.get(selector, selector) for selector in entry['selectors']]
        for role in good['component_roles']: role['selector'] = remap.get(role['selector'], role['selector'])
        good['bindings'][0]['images'] = [{'relationship_id': 'rIdImage', 'selector': 'mg1/prompt/1'}]
        good['component_roles'].append({'selector': 'mg1/prompt/1', 'role': 'diagram', 'label_owner_id': None})
        good['asset_semantics'] = [{'selector': 'mg1/prompt/1', 'kind': 'mind_map', 'blank_count': 2}]
        validate_bounded_repair(good, feedback)
        for mutate in (lambda p: p['bindings'][0]['images'][0].update(relationship_id='rIdOther'),
                       lambda p: p['bindings'][0]['images'][0].update(selector='q11/prompt/1'),
                       lambda p: p['asset_semantics'][0].update(blank_count=3)):
            bad = deepcopy(good); mutate(bad)
            with self.assertRaises(ValueError): validate_bounded_repair(bad, feedback)

    def test_unsupported_old_source_or_missing_roles_does_not_require_this_repair(self):
        from services.workbench.semantic_rebind_feedback_candidate import rejected_feedback_candidate
        self.assertTrue(rejected_feedback_candidate(self.previous, self.job, self.bundle))
        for change in ('source', 'roles'):
            previous = deepcopy(self.previous)
            if change == 'source': previous['semantic_proposal']['source_sha256'] = '0' * 64
            else: previous['semantic_proposal']['component_roles'].pop()
            self.assertFalse(rejected_feedback_candidate(previous, self.job, self.bundle))
        self.runtime.adapter.get_terminal = Mock(side_effect=TimeoutError)
        self.assertIsNone(freeze_rejected_feedback(self.previous, self.job, self.bundle, self.runtime))
        self.assertTrue(rejected_feedback_candidate(self.previous, self.job, self.bundle))

    def test_runtime_keeps_frozen_manifest_coverage_owner_contract_and_raw_rejection(self):
        from services.api.settings import settings
        from services.workbench.semantic_rebind_runtime import TemplateSemanticRebindRuntime
        job = {**self.job, 'semantic_repair_feedback': self.feedback,
               'deadline_utc': '2026-10-20T23:00:00+00:00'}
        with patch.object(settings, 'deepseek_model_id', 'model'):
            request = TemplateSemanticRebindRuntime(adapter=object())._request(job, self.bundle)
        payload = request.input_payload['input']
        self.assertEqual(payload['frozen_manifest'], {'source_sha256': self.bundle['assets'][0]['sha256'],
                                                     'student_section_id': None})
        self.assertEqual(payload['required_component_role_count'], 6)
        self.assertEqual(payload['rejected_semantic_repair']['rejected_proposal'], self.previous['semantic_proposal'])
        self.assertNotIn('material_title', payload['owner_role_contract']['q11']['text_roles'])
        self.assertNotIn('owner_targets', payload)
