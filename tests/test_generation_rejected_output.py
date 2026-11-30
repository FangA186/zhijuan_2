"""A completed valid result cannot be discarded to trigger another paid attempt."""
import json
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch
from services.workbench.generation_rejected_output import rejected_output_proof
from tests.test_student_generation import PUBLIC, SPEC, SLOT


class RejectedOutputTests(unittest.TestCase):
    def proof(self, native, *, validation=None):
        repo = Mock(); repo.results.return_value = []
        job = {'job_id': 'j', 'spec_revision': 1, 'revision': 1, 'spec_snapshot': SPEC}
        slot = {**SLOT, 'slot_id': 's1', 'order': 1}
        with ExitStack() as stack:
            stack.enter_context(patch('services.workbench.generation_rejected_output.effective_native_slot', return_value=dict(slot)))
            stack.enter_context(patch('services.workbench.generation_rejected_output.reference_text_for_originality', return_value=[]))
            if validation:
                stack.enter_context(patch('services.workbench.generation_rejected_output.validate_student', return_value=validation))
            result = rejected_output_proof(job, slot, native, repo)
        repo.run_stage.assert_not_called()
        return result

    def test_valid_result_requires_get_recovery_not_a_new_paid_call(self):
        native = {'output': json.dumps({'public': PUBLIC})}
        with self.assertRaisesRegex(ValueError, '请恢复原结果'):
            self.proof(native, validation={'rule_checks': []})

    def test_private_or_invalid_output_is_only_hashed_not_exported(self):
        native = {'output': json.dumps({'public': PUBLIC, 'private': {'answer': 'SECRET'}})}
        proof = self.proof(native)
        self.assertEqual(proof['provider_result'], 'COMPLETED_OUTPUT_REJECTED')
        self.assertTrue(proof['rejection_codes'])
        self.assertNotIn('SECRET', json.dumps(proof))
        self.assertEqual(len(proof['rejected_output_sha256']), 64)

    def test_business_failure_retains_only_rule_codes(self):
        proof = self.proof({'output': json.dumps({'public': PUBLIC})}, validation={
            'rule_checks': [{'check_code': 'NATIVE_COMPONENT_SHAPE', 'status': 'FAIL',
                            'evidence_summary': 'PRIVATE_NOT_EXPORTED'}]})
        self.assertEqual(proof['rejection_codes'], ['NATIVE_COMPONENT_SHAPE'])
        self.assertNotIn('PRIVATE_NOT_EXPORTED', json.dumps(proof))


if __name__ == '__main__': unittest.main()
