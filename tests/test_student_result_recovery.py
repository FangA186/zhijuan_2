"""Original completed public output recovery has no paid dispatch or unknown-run mutation."""
import copy
import json
import hashlib
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch
from services.api.student_recovery_guard import assert_completed_student_run, assert_recovery_snapshot
from services.exam.student_result_recovery import recover_completed_student_slot
from tests.test_student_generation import PUBLIC, SPEC, SLOT
from tests.test_native_template_workflow import fixture as native_fixture
from tests.test_native_public_renderer import source
from services.workbench.native_template_workflow import compile_proposal, freeze_native
from services.workbench.native_requirements import content_requirements


def fixture():
    slot = {**SLOT, 'slot_id': 's1', 'order': 1, 'status': 'AUTHORING', 'repair_attempt': 1}
    record = {'run_id': 'run_original', 'state': 'completed', 'native_status': 'completed',
              'native_completed': True, 'partial': False, 'task_ref': 'j:s1:author', 'output_valid': False}
    return {'job_id': 'j', 'exam_id': 'e', 'status': 'RECONCILING', 'version': 7,
            'generation_mode': 'student_only', 'spec_snapshot': {**SPEC, 'generation_mode': 'student_only'},
            'spec_revision': 1, 'revision': 1, 'slots': [slot], 'usage_status': 'UNKNOWN',
            'plan_snapshot': {'template_snapshot': {}}, 'reference_layout_snapshot': {'mode': 'native'},
            'run_refs': {'s1': {'author': record, 'author:repair:1': {'run_id': 'run_unknown'}}}}


class StudentResultRecoveryTests(unittest.TestCase):
    def service(self, candidate=None, status='completed'):
        job = fixture()
        repo = Mock()
        repo.results.return_value = []
        adapter = Mock()
        adapter.get_terminal.return_value = {
            'run_id': 'run_original', 'status': status, 'completed': True, 'partial': False,
            'output': json.dumps(candidate or {'public': {**PUBLIC, 'order': 1, 'template_slot_id': 'sec1:slot:1'}})}
        stack = ExitStack()
        _, bundle, structure, proposal = native_fixture()
        raw = source('参考题', '')
        bundle['assets'][0]['sha256'] = hashlib.sha256(raw).hexdigest()
        proposal['source_sha256'] = bundle['assets'][0]['sha256']
        proposal['bindings'][1].update(action='blank', answer_space_for='q1')
        stack.enter_context(patch('services.workbench.native_template_workflow.TemplateFileStore',
            return_value=Mock(read=Mock(return_value=raw))))
        native = compile_proposal(bundle, structure, proposal)
        job['reference_layout_snapshot'] = freeze_native(native, structure, bundle)
        job['workbench_session_id'] = 'w'
        job['slots'][0].update(template_slot_id='sec1:slot:1', answer_space_lines=1, native_content_requirements=
            content_requirements(native['manifest'], native['question_slots'])['sec1:slot:1'])
        repo.get_by_job_id.return_value = copy.deepcopy(job)
        stack.enter_context(patch('services.workbench.repository.WorkbenchRepository', return_value=Mock(
            get=Mock(return_value={'exam_id': 'e', 'state': {'structure': structure, 'native_template': native}}))))
        stack.enter_context(patch('services.template_documents.repository.TemplateDocumentRepository',
            return_value=Mock(get_source_bundle=Mock(return_value=bundle))))
        for name in ('validate_spec', 'frozen_template_context', 'validate_generation_slot'):
            stack.enter_context(patch('services.exam.student_result_recovery.' + name))
        stack.enter_context(patch('services.exam.student_result_recovery.reference_text_for_originality', return_value=[]))
        self.addCleanup(stack.close)
        return job, repo, adapter

    def test_get_completed_original_and_revalidate_without_altering_run_records(self):
        job, repo, adapter = self.service()
        recover_completed_student_slot('j', 's1', 'run_original', repository=repo, adapter=adapter)
        adapter.get_terminal.assert_called_once_with('run_original')
        adapter.run_stage.assert_not_called()
        args = repo.complete_slot.call_args
        self.assertEqual(args.args[:3], ('j', 's1', 7))
        self.assertEqual(args.kwargs, {'recovery_run_id': 'run_original'})
        self.assertEqual(args.args[4]['overall_status'], 'REVIEW')
        self.assertEqual(repo.get_by_job_id.return_value['run_refs'], job['run_refs'])

    def test_private_invalid_scores_and_unknown_run_never_store(self):
        for candidate, status in (({'public': PUBLIC, 'private': {}}, 'completed'),
                                  ({'public': {**PUBLIC, 'score_x100': 1}}, 'completed'),
                                  ({'public': PUBLIC}, 'failed')):
            with self.subTest(status=status, candidate_keys=list(candidate)):
                _, repo, adapter = self.service(candidate, status)
                with self.assertRaises(ValueError):
                    recover_completed_student_slot('j', 's1', 'run_original', repository=repo, adapter=adapter)
                repo.complete_slot.assert_not_called()

    def test_wrong_mode_status_run_or_terminal_receipt_rejected(self):
        for change in ('mode', 'status', 'run', 'partial', 'native_completed'):
            job = fixture()
            if change == 'mode': job['generation_mode'] = 'full'
            elif change == 'status': job['status'] = 'RUNNING'
            elif change == 'run': job['run_refs']['s1']['author']['run_id'] = 'run_other'
            else: job['run_refs']['s1']['author'][change] = True if change == 'partial' else False
            with self.subTest(change=change), self.assertRaises((ValueError, RuntimeError)):
                assert_completed_student_run(job, 's1', 'run_original')

    def test_atomic_guard_rejects_changed_blueprint_or_existing_result(self):
        job = fixture()
        revision = {'spec_revision': 1, 'plan_revision': 1, 'question_revision_id': 'j:s1'}
        validation = {'generation_mode': 'student_only', 'overall_status': 'REVIEW', 'revision': revision}
        for changed in (True, False):
            conn = Mock()
            draft = {'spec_revision': 1, 'spec': job['spec_snapshot'],
                     'blueprint': {} if changed else job['plan_snapshot']}
            conn.execute.return_value.fetchone.side_effect = [(draft,), (1,)]
            with self.subTest(changed=changed), self.assertRaises(RuntimeError):
                assert_recovery_snapshot(conn, job, 's1', 'run_original', {'public': PUBLIC}, validation)


if __name__ == '__main__':
    unittest.main()
