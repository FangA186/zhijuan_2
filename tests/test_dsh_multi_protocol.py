"""Tests for DSH multi-protocol support (Anthropic, OpenAI Completions/Responses, Gemini)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from services.agent_runtime.dsh.protocol import (
    dsh_provider_id, normalize_base_url, normalize_protocol, pi_ai_patch_rows,
)
from services.agent_runtime.dsh.provider_proxy import ProviderProxy


class DshMultiProtocolTests(unittest.TestCase):
    def test_protocol_aliases_and_base_url_normalization(self):
        self.assertEqual(normalize_protocol(None), 'deepseek-official')
        self.assertEqual(normalize_protocol('anthropic'), 'deepseek-official')
        self.assertEqual(normalize_protocol('claude'), 'anthropic-messages')
        self.assertEqual(normalize_protocol('openai'), 'openai-completions')
        self.assertEqual(normalize_protocol('responses'), 'openai-responses')
        self.assertEqual(normalize_protocol('gemini'), 'google-generative-ai')
        with self.assertRaises(ValueError):
            normalize_protocol('unknown-proto')

        self.assertEqual(dsh_provider_id('deepseek-official'), 'deepseek-official')
        self.assertEqual(dsh_provider_id('openai-completions'), 'zhijuan-custom')

        self.assertEqual(normalize_base_url('openai-completions', 'https://direct.521cgg.com'), 'https://direct.521cgg.com/v1')
        self.assertEqual(normalize_base_url('openai-completions', 'https://direct.521cgg.com/v1'), 'https://direct.521cgg.com/v1')
        self.assertEqual(normalize_base_url('openai-responses', 'https://direct.521cgg.com'), 'https://direct.521cgg.com/v1')
        self.assertEqual(normalize_base_url('google-generative-ai', 'https://direct.521cgg.com'), 'https://direct.521cgg.com/v1beta')
        self.assertEqual(normalize_base_url('google-generative-ai', 'https://direct.521cgg.com/v1beta'), 'https://direct.521cgg.com/v1beta')
        self.assertEqual(normalize_base_url('anthropic-messages', 'https://direct.521cgg.com/v1'), 'https://direct.521cgg.com')

        self.assertEqual(pi_ai_patch_rows('deepseek-official', 'm1', 'https://x.com'), [])
        rows = pi_ai_patch_rows('openai-completions', 'gpt-test', 'https://direct.521cgg.com')
        self.assertEqual(len(rows), 1)
        self.assertIn('id: llm-pi-ai', rows[0])
        self.assertIn('"openai-completions"', rows[0])
        self.assertIn('"image"', rows[0])

    def test_provider_proxy_supports_all_four_protocols_with_strict_auth(self):
        seen = []

        class Upstream(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get('Content-Length', '0'))
                raw = self.rfile.read(length)
                seen.append({
                    'path': self.path,
                    'auth': self.headers.get('Authorization'),
                    'x_api_key': self.headers.get('x-api-key'),
                    'x_goog_api_key': self.headers.get('x-goog-api-key'),
                    'body': json.loads(raw.decode('utf-8')) if raw else {},
                })
                body = b'{"ok":true}'
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        srv = ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{srv.server_port}'
        cases = (
            ('openai-completions', '/v1/chat/completions', lambda tok: {'Authorization': f'Bearer {tok}'}, '/v1/chat/completions', 'auth', 'Bearer sk-real'),
            ('openai-responses', '/v1/responses', lambda tok: {'Authorization': f'Bearer {tok}'}, '/v1/responses', 'auth', 'Bearer sk-real'),
            ('anthropic-messages', '/v1/messages', lambda tok: {'x-api-key': tok}, '/v1/messages', 'x_api_key', 'sk-real'),
            ('google-generative-ai', '/v1beta/models/gemini-4-hydrogen:streamGenerateContent?alt=sse', lambda tok: {'x-goog-api-key': tok}, '/v1beta/models/gemini-4-hydrogen:streamGenerateContent?alt=sse', 'x_goog_api_key', 'sk-real'),
        )
        try:
            for proto, path, hdr_fn, exp_path, exp_hdr_key, exp_hdr_val in cases:
                seen.clear()
                proxy = ProviderProxy(base, 'sk-real', time.time() + 15, protocol=proto)
                try:
                    # Wrong token -> 403
                    bad_req = Request(proxy.url + path, data=b'{}', headers={'Content-Type': 'application/json', **hdr_fn('wrong')}, method='POST')
                    with self.assertRaises(HTTPError) as ctx:
                        urlopen(bad_req, timeout=5)
                    self.assertEqual(ctx.exception.code, 403)
                    ctx.exception.close()
                    # Disallowed path -> 404
                    bad_path = Request(proxy.url + '/v1/admin/secret', data=b'{}', headers={'Content-Type': 'application/json', **hdr_fn(proxy.token)}, method='POST')
                    with self.assertRaises(HTTPError) as ctx2:
                        urlopen(bad_path, timeout=5)
                    self.assertEqual(ctx2.exception.code, 404)
                    ctx2.exception.close()
                    # Valid request -> forwarded with real key
                    payload = b'{"tools":[{"type":"function","name":"t"}]}' if proto == 'openai-responses' else b'{}'
                    ok_req = Request(proxy.url + path, data=payload, headers={'Content-Type': 'application/json', **hdr_fn(proxy.token)}, method='POST')
                    with urlopen(ok_req, timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        self.assertEqual(json.loads(resp.read()), {'ok': True})
                    self.assertEqual(len(seen), 1)
                    self.assertEqual(seen[0]['path'], exp_path)
                    self.assertEqual(seen[0][exp_hdr_key], exp_hdr_val)
                    if proto == 'openai-responses':
                        self.assertIs(seen[0]['body'].get('parallel_tool_calls'), False)
                finally:
                    proxy.close()
        finally:
            srv.shutdown()
            srv.server_close()

    def test_responses_sse_repairer_splits_concatenated_parallel_tool_calls(self):
        from services.agent_runtime.dsh.responses_sse_repair import ResponsesSseRepairer, split_concatenated_json
        concat = '{"file_path":"a.png"}{"file_path":"b.png"}{"file_path":"c.png"}'
        self.assertEqual(split_concatenated_json(concat), ['{"file_path":"a.png"}', '{"file_path":"b.png"}', '{"file_path":"c.png"}'])
        self.assertEqual(split_concatenated_json('{"file_path":"a.png"}'), ['{"file_path":"a.png"}'])
        stream = (
            'event: response.output_item.added\n'
            'data: {"type":"response.output_item.added","output_index":0,"item":{"type":"function_call","id":"item_1","call_id":"toolu_1","name":"read_image","arguments":""}}\n\n'
            'event: response.function_call_arguments.delta\n'
            f'data: {json.dumps({"type": "response.function_call_arguments.delta", "item_id": "item_1", "output_index": 0, "delta": concat})}\n\n'
            'event: response.output_item.done\n'
            f'data: {json.dumps({"type": "response.output_item.done", "output_index": 0, "item": {"type": "function_call", "id": "item_1", "call_id": "toolu_1", "name": "read_image", "arguments": concat}})}\n\n'
            'event: response.completed\n'
            f'data: {json.dumps({"type": "response.completed", "response": {"status": "completed", "output": [{"type": "function_call", "id": "item_1", "call_id": "toolu_1", "name": "read_image", "arguments": concat}]}})}\n\n'
        ).encode('utf-8')
        rep = ResponsesSseRepairer()
        repaired = (rep.feed(stream[:120]) + rep.feed(stream[120:]) + rep.flush()).decode('utf-8')
        done_items = [
            json.loads(line[5:].strip())
            for frame in repaired.split('\n\n')
            for line in frame.splitlines()
            if line.startswith('data:') and '"response.output_item.done"' in line
        ]
        self.assertEqual(len(done_items), 3)
        self.assertEqual([d['output_index'] for d in done_items], [0, 1, 2])
        self.assertEqual([d['item']['call_id'] for d in done_items], ['toolu_1', 'toolu_1_1', 'toolu_1_2'])
        self.assertEqual([json.loads(d['item']['arguments'])['file_path'] for d in done_items], ['a.png', 'b.png', 'c.png'])


if __name__ == '__main__':
    unittest.main()
