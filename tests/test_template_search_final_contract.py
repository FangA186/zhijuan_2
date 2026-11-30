"""Native terminal status is required; only search reads results from trusted storage."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

import httpx
from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.http_adapter import HermesHttpAdapter


class SearchFinalContractTests(unittest.TestCase):
    def execute(self, role='template_search', grant='isolated-local-template-search', **terminal):
        state = {'run_id': 'run_test', 'status': 'completed', 'completed': True,
                 'output': '这里是自然语言总结，包括不可信的候选成功声明。',
                 'usage': {'input_tokens': 12, 'output_tokens': 3}, **terminal}
        def respond(request):
            return httpx.Response(202, json={'run_id': 'run_test'}) if request.method == 'POST' else httpx.Response(200, json=state)
        request = RunRequest(task_ref='test', provider='deepseek', model_id='deepseek-flash', role=role,
            input_payload={}, schema_name='template_search_candidates', skill_bundle_hash='', policy_hash='',
            max_iterations=1, deadline_utc=(datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat(),
            capability_grant_ref=grant)
        with httpx.Client(transport=httpx.MockTransport(respond)) as client, \
                patch('services.hermes_adapter.http_adapter.RunStream'):
            return HermesHttpAdapter('http://fixture', 'fixture-key', client, 0).run_stage(request)

    def test_known_complete_search_ignores_final_prose_and_reports_real_usage(self):
        result = self.execute()
        self.assertEqual(result.status, 'SUCCEEDED')
        self.assertEqual(result.payload, {})
        self.assertEqual(result.usage, {'input_tokens': 12, 'output_tokens': 3})

    def test_prose_exception_is_not_available_to_other_roles_or_grants(self):
        for role, grant in [('author', 'isolated-local-generation'), ('solver', 'isolated-local-generation'),
                            ('reviewer', 'isolated-local-generation'), ('template_search', 'wrong-grant')]:
            with self.subTest(role=role, grant=grant):
                result = self.execute(role, grant)
                self.assertEqual(result.status, 'FAILED')
                self.assertTrue(result.error_code.startswith('HERMES_OUTPUT_INVALID'))

    def test_partial_interrupted_failed_and_cancelled_search_never_succeed(self):
        for fields in ({'partial': True}, {'completed': False}, {'status': 'interrupted'},
                       {'status': 'failed'}, {'status': 'cancelled'}):
            with self.subTest(fields=fields):
                self.assertNotEqual(self.execute(**fields).status, 'SUCCEEDED')


if __name__ == '__main__':
    unittest.main()
