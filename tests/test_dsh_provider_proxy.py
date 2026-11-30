import threading
import time
import unittest
import tempfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from services.agent_runtime.dsh.provider_proxy import NoRedirect, ProviderProxy


class ProxyContractTests(unittest.TestCase):
    def serve(self, handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def request(self, proxy, path, token):
        req = Request(proxy.url + path, data=b"{}", headers={
            "x-api-key": token,
            "Content-Type": "application/json",
        }, method="POST")
        try:
            with build_opener(NoRedirect()).open(req, timeout=3) as response:
                return response.code
        except HTTPError as exc:
            exc.close()
            return exc.code

    def test_rejects_unapproved_path_and_token(self):
        seen = []

        class Upstream(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(200); self.end_headers()
            def log_message(self, *_): pass

        upstream = self.serve(Upstream)
        proxy = ProviderProxy(f"http://127.0.0.1:{upstream.server_port}/v1", "upstream-key", time.time()+10)
        self.addCleanup(proxy.close)
        self.assertEqual(self.request(proxy, "/models", proxy.token), 404)
        self.assertEqual(self.request(proxy, "/v1/messages", "wrong-token"), 403)
        self.assertEqual(seen, [])

    def test_forwards_only_messages_and_does_not_follow_redirect(self):
        seen = []

        class RedirectTarget(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append("redirect-target")
                self.send_response(200); self.end_headers()
            def log_message(self, *_): pass

        target = self.serve(RedirectTarget)

        class RedirectUpstream(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append((self.path, self.headers.get("x-api-key")))
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{target.server_port}/collect")
                self.end_headers()
            def log_message(self, *_): pass

        upstream = self.serve(RedirectUpstream)
        proxy = ProviderProxy(f"http://127.0.0.1:{upstream.server_port}/v1", "upstream-key", time.time()+10)
        self.addCleanup(proxy.close)
        self.assertEqual(self.request(proxy, "/v1/messages", proxy.token), 302)
        self.assertEqual(seen, [("/v1/messages", "upstream-key")])

    def test_multiple_steps_are_forwarded_without_local_request_cap(self):
        seen = []

        class Upstream(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_): pass

        upstream = self.serve(Upstream)
        proxy = ProviderProxy(f"http://127.0.0.1:{upstream.server_port}", "test-key", time.time()+20)
        self.addCleanup(proxy.close)
        statuses = [self.request(proxy, "/v1/messages", proxy.token) for _ in range(15)]
        self.assertEqual(statuses, [200] * 15)
        self.assertEqual(len(seen), 15)
        self.assertEqual(proxy.requests, 15)

    def test_deadline_still_blocks_before_upstream(self):
        proxy = ProviderProxy("http://127.0.0.1:1", "test-key", time.time()-1)
        self.addCleanup(proxy.close)
        self.assertEqual(self.request(proxy, "/v1/messages", proxy.token), 504)
        self.assertEqual(proxy.diagnostics, [])

    def test_launcher_does_not_turn_iteration_hint_into_http_cap(self):
        from services.agent_runtime.dsh.launch import launch_client
        seen = []

        class Upstream(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_): pass

        upstream = self.serve(Upstream)
        adapter = SimpleNamespace(base_url=f"http://127.0.0.1:{upstream.server_port}",
                                  api_key="test-key", dsh_bin="unused", default_model="test",
                                  reasoning_effort="high", max_tokens=100)
        for role in ('draft_author', 'material_understanding', 'layout_visual_reviewer', 'error_explainer'):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as home:
                request = SimpleNamespace(role=role, material_paths=('test.docx',), max_iterations=1,
                    deadline_utc=(datetime.now(timezone.utc)+timedelta(seconds=20)).isoformat())
                with patch('services.agent_runtime.dsh.launch.tempfile.mkdtemp', return_value=home), \
                     patch('services.agent_runtime.dsh.launch.prepare_tool_policy'), \
                     patch('services.agent_runtime.dsh.launch.BoundedDshClient'):
                    client = launch_client(adapter, request, home)
                proxy = client.provider_proxy
                try:
                    self.assertEqual(self.request(proxy, '/v1/messages', proxy.token), 200)
                    self.assertEqual(self.request(proxy, '/v1/messages', proxy.token), 200)
                finally:
                    proxy.close()
        self.assertEqual(len(seen), 8)

    def test_real_upstream_rate_limit_is_preserved_without_proxy_retry(self):
        seen = []

        class Upstream(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(429)
                self.end_headers()

            def log_message(self, *_): pass

        upstream = self.serve(Upstream)
        proxy = ProviderProxy(f"http://127.0.0.1:{upstream.server_port}", "test-key", time.time()+10)
        self.addCleanup(proxy.close)
        self.assertEqual(self.request(proxy, "/v1/messages", proxy.token), 429)
        self.assertEqual(len(seen), 1)
        self.assertEqual(proxy.diagnostics, [{'stage': 'upstream', 'status': 429}])


if __name__ == "__main__":
    unittest.main()
