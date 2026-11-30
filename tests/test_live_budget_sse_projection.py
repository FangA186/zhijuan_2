"""Response snapshots and event extras never expose provider private fields."""
import json
import unittest
from tools.live_budget_sse import encode_public_sse_frame
from tools.live_budget_responses import public_response

PRIVATE = 'SENTINEL_PRIVATE_THOUGHT'


class SseProjectionTests(unittest.TestCase):
    def response(self):
        return {'id': 'resp1', 'model': 'gpt-6.1-sol', 'instructions': PRIVATE,
                'reasoning': {'summary': PRIVATE}, 'metadata': {'key': PRIVATE},
                'output': [{'type': 'reasoning', 'content': PRIVATE},
                           {'type': 'message', 'role': 'assistant', 'reasoning': PRIVATE,
                            'content': [{'type': 'output_text', 'text': '{}', 'reasoning': PRIVATE},
                                        {'type': 'reasoning', 'text': PRIVATE}]}]}

    def test_every_response_snapshot_uses_public_projection(self):
        for event_type in ('response.created', 'response.in_progress', 'response.completed'):
            with self.subTest(event_type=event_type):
                diagnostics = {}
                event = {'type': event_type, 'response': self.response(), 'reasoning': PRIVATE}
                wire = encode_public_sse_frame([b'data: ' + json.dumps(event).encode()], diagnostics)
                self.assertNotIn(PRIVATE.encode(), wire)
                self.assertIn(b'"text": "{}"', wire)
                self.assertFalse(diagnostics.get('protocol_error', False))

    def test_public_sync_response_has_no_private_or_arbitrary_provider_fields(self):
        projected = public_response(self.response())
        self.assertNotIn(PRIVATE, json.dumps(projected))
        self.assertEqual(projected['output'][0]['content'][0]['text'], '{}')

    def test_known_delta_event_drops_unexpected_fields(self):
        event = {'type': 'response.output_text.delta', 'delta': '{}', 'reasoning': PRIVATE,
                 'provider_error': PRIVATE, 'logprobs': [{'token': PRIVATE}]}
        wire = encode_public_sse_frame([b'data: ' + json.dumps(event).encode()], {})
        self.assertNotIn(PRIVATE.encode(), wire)
        self.assertIn(b'"delta": "{}"', wire)

    def test_nested_item_and_content_parts_drop_reasoning(self):
        for event in ({'type': 'response.output_item.added', 'item': self.response()['output'][1]},
                      {'type': 'response.content_part.added', 'part': {'type': 'output_text', 'text': '{}',
                                                                     'reasoning': PRIVATE}}):
            wire = encode_public_sse_frame([b'data: ' + json.dumps(event).encode()], {})
            self.assertNotIn(PRIVATE.encode(), wire)
            self.assertIn(b'{}', wire)
