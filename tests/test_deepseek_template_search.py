"""No live API calls: server evidence, native usage and unknown-state contracts."""
import unittest
from unittest.mock import patch

from services.template_search.deepseek_search import (
    SearchOutcomeUnknown, SearchProviderError, _payload, search,
)


def response():
    return {'id': 'message-fixture', 'usage': {'input_tokens': 12, 'output_tokens': 3,
             'server_tool_use': {'web_search_requests': 1}}, 'content': [
        {'type': 'thinking', 'thinking': 'PRIVATE_REASONING_MUST_NOT_LEAK'},
        {'type': 'server_tool_use', 'id': 'srv1', 'name': 'web_search', 'input': {'query': '语文'}},
        {'type': 'web_search_tool_result', 'tool_use_id': 'srv1', 'content': [
            {'type': 'web_search_result', 'url': 'https://school.example/paper.pdf',
             'title': '参考卷', 'encrypted_content': 'OPAQUE_CONTENT_MUST_NOT_LEAK'}]},
        {'type': 'text', 'text': 'Do not trust this invented link: https://made-up.example/paper.pdf'},
    ]}


class DeepSeekTemplateSearchTests(unittest.TestCase):
    def call(self, payload=None, status=200):
        with patch('services.template_search.deepseek_search._wire_request',
                   return_value=(status, payload if payload is not None else response(), None)) as wire:
            result = search('语文', model='deepseek-flash', api_key='test-only', timeout=5)
            wire.assert_called_once()
            return result

    def test_only_server_sources_and_real_usage_are_returned(self):
        result = self.call()
        self.assertEqual(result.results[0]['url'], 'https://school.example/paper.pdf')
        self.assertEqual(result.request_id, 'message-fixture')
        self.assertEqual(result.usage['input_tokens'], 12)
        self.assertNotIn('MUST_NOT_LEAK', repr(result))
        self.assertNotIn('made-up.example', repr(result))
        request = _payload('only data', 'deepseek-flash')
        self.assertEqual(request['tool_choice'], {'type': 'auto'})
        self.assertEqual(request['tools'][0]['max_uses'], 1)

    def test_summaries_or_mismatched_tool_results_cannot_claim_search(self):
        summary = response()
        summary['content'] = [{'type': 'text', 'text': 'Found https://example.com'}]
        summary['usage'].pop('server_tool_use')
        mismatch = response()
        mismatch['content'][2]['tool_use_id'] = 'wrong-call'
        for item in (summary, mismatch):
            with self.subTest(item=item), self.assertRaises(SearchProviderError):
                self.call(item)

    def test_native_fanout_is_rejected_with_usage_and_error_events_preserved(self):
        payload = response()
        payload['usage']['server_tool_use']['web_search_requests'] = 2
        payload['content'].extend([
            {'type': 'server_tool_use', 'id': 'srv2', 'name': 'web_search', 'input': {'query': 'again'}},
            {'type': 'web_search_tool_result', 'tool_use_id': 'srv2', 'content': [
                {'type': 'web_search_tool_result_error', 'error_code': 'max_uses_exceeded'}]},
        ])
        with self.assertRaises(SearchProviderError) as raised:
            self.call(payload)
        self.assertEqual(raised.exception.code, 'SEARCH_NATIVE_LIMIT_EXCEEDED')
        self.assertEqual(raised.exception.usage['server_tool_use']['web_search_requests'], 2)
        self.assertIn('max_uses_exceeded', repr(raised.exception.tool_events))

    def test_missing_usage_and_transport_unknown_never_retry(self):
        payload = response()
        del payload['usage']
        with self.assertRaises(SearchOutcomeUnknown):
            self.call(payload)
        with patch('services.template_search.deepseek_search._wire_request',
                   side_effect=SearchOutcomeUnknown('SEARCH_TRANSPORT_UNKNOWN')) as wire:
            with self.assertRaises(SearchOutcomeUnknown):
                search('语文', model='deepseek-flash', api_key='test-only', timeout=5)
            wire.assert_called_once()

    def test_rejections_and_unknown_http_are_separate(self):
        with self.assertRaises(SearchProviderError) as rejected:
            self.call({}, 401)
        self.assertEqual(rejected.exception.status, 'FAILED')
        with self.assertRaises(SearchOutcomeUnknown):
            self.call({}, 503)
        missing = response()
        missing['content'][2]['content'] = []
        self.assertEqual(self.call(missing).results, [])


if __name__ == '__main__':
    unittest.main()
