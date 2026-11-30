import unittest
from unittest.mock import patch
from services.workbench.requirements_hint import requirements_hint


class RequirementsHintTests(unittest.TestCase):
    def test_old_program_and_unversioned_cache_are_ignored(self):
        self.assertIsNone(requirements_hint({'image_scope_hint': {'scope':'第四单元'}}))

    def test_ready_requires_current_source_identity(self):
        state={'scope_prefill':{'status':'READY','epoch':'same','result':{'scope_text':'1—8课；第4课除外'}}}
        with patch('services.workbench.scope_prefill_contract.epoch',return_value='same'):
            self.assertEqual(requirements_hint(state,{'state':state})['scope'],'1—8课；第4课除外')
        with patch('services.workbench.scope_prefill_contract.epoch',return_value='changed'):
            self.assertEqual(requirements_hint(state,{'state':state})['scope'],'')
        self.assertIsNone(requirements_hint(state))

    def test_failure_and_review_do_not_fill(self):
        for status in ('FAILED','RECONCILING'):
            hint=requirements_hint({'scope_prefill':{'status':status,'result':{'scope_text':'must not fill'}}})
            self.assertEqual(hint['scope'],'')
