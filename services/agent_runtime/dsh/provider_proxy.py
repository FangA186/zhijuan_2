"""Host-side single-endpoint model proxy keeping real API keys outside the sandbox."""
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
import threading
import time
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urlparse, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .protocol import normalize_base_url, normalize_protocol

_GEMINI_PATH_RE = re.compile(r'^/(?:v1beta|v1)/models/[A-Za-z0-9._:@-]+:(?:streamGenerateContent|generateContent)$')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(newurl, code, 'redirect denied', headers, fp)


def _check_local_auth(headers, query_pairs, token, protocol):
    if protocol in {'deepseek-official', 'anthropic-messages'}:
        return headers.get('x-api-key') == token
    if protocol in {'openai-completions', 'openai-responses'}:
        auth = headers.get('Authorization') or headers.get('authorization') or ''
        return auth == f'Bearer {token}'
    if protocol == 'google-generative-ai':
        if headers.get('x-goog-api-key') == token:
            return True
        return any(k == 'key' and v == token for k, v in query_pairs)
    return False


def _upstream_target(base, raw_path, protocol, api_key):
    parts = urlsplit(raw_path)
    path = parts.path
    query_pairs = parse_qsl(parts.query, keep_blank_values=True)
    if protocol in {'deepseek-official', 'anthropic-messages'}:
        if path not in {'/v1/messages', '/messages'}:
            return None, None
        clean = base[:-3] if base.endswith('/v1') else base
        url = clean + ('/v1/messages' if path == '/messages' else path)
        headers = {'Content-Type': 'application/json', 'x-api-key': api_key, 'anthropic-version': '2023-06-01'}
        return url, headers
    if protocol == 'openai-completions':
        if path not in {'/v1/chat/completions', '/chat/completions'}:
            return None, None
        suffix = '/chat/completions'
        url = base + suffix if base.endswith('/v1') else base + '/v1' + suffix
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}
        return url, headers
    if protocol == 'openai-responses':
        if path not in {'/v1/responses', '/responses'}:
            return None, None
        suffix = '/responses'
        url = base + suffix if base.endswith('/v1') else base + '/v1' + suffix
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}
        return url, headers
    if protocol == 'google-generative-ai':
        if not _GEMINI_PATH_RE.match(path):
            return None, None
        sub = path.removeprefix('/v1beta').removeprefix('/v1')
        filtered = [(k, v) for k, v in query_pairs if k != 'key']
        qs = ('?' + urlencode(filtered)) if filtered else ''
        url = base + sub + qs
        headers = {'Content-Type': 'application/json', 'x-goog-api-key': api_key}
        return url, headers
    return None, None


def _normalize_request_body(body, protocol):
    if protocol != 'openai-responses':
        return body
    try:
        payload = json.loads(body.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        return body
    if isinstance(payload, dict) and payload.get('tools') and 'parallel_tool_calls' not in payload:
        payload['parallel_tool_calls'] = False
        return json.dumps(payload, ensure_ascii=False).encode('utf-8')
    return body


class ProviderProxy:
    def __init__(self, base_url, api_key, deadline, *, protocol='deepseek-official', budget_hook=None):
        proto = normalize_protocol(protocol)
        base = normalize_base_url(proto, base_url).rstrip('/')
        parsed = urlparse(base)
        if parsed.scheme not in {'https', 'http'} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('DSH_PROVIDER_ENDPOINT_INVALID')
        self.protocol = proto
        self.diagnostics = []
        self.requests = 0
        self.lock = threading.Lock()
        self.token = secrets.token_urlsafe(32)
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                parts = urlsplit(self.path)
                query_pairs = parse_qsl(parts.query, keep_blank_values=True)
                if not _check_local_auth(self.headers, query_pairs, owner.token, proto):
                    owner.diagnostics.append({'stage': 'local_auth', 'status': 403})
                    body = b'{"type":"error","error":{"type":"local_proxy_auth_error","code":"local_proxy_auth_failed","message":"local proxy authentication failed"}}'
                    self.send_response(403)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(body)))
                    self.send_header('Connection', 'close')
                    self.end_headers()
                    self.wfile.write(body)
                    return
                upstream_url, upstream_headers = _upstream_target(base, self.path, proto, api_key)
                if not upstream_url:
                    self.send_error(404)
                    return
                with owner.lock:
                    owner.requests += 1
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if not 0 < length <= 12 * 1024 * 1024:
                        self.send_error(413)
                        return
                    remaining = deadline - time.time()
                    if remaining <= 0:
                        self.send_error(504)
                        return
                    self.connection.settimeout(min(remaining, 30))
                    body = _normalize_request_body(self.rfile.read(length), proto)
                    reservation_id = None
                    if budget_hook is not None:
                        try:
                            reservation_id = budget_hook.before_request(body, proto)
                        except Exception as exc:
                            err = json.dumps({'type': 'error', 'error': {'type': 'budget_error', 'message': str(exc)}}).encode('utf-8')
                            self.send_response(402)
                            self.send_header('Content-Type', 'application/json')
                            self.send_header('Content-Length', str(len(err)))
                            self.end_headers()
                            self.wfile.write(err)
                            return
                    request = Request(upstream_url, data=body, headers=upstream_headers, method='POST')
                    try:
                        response = build_opener(NoRedirect()).open(request, timeout=remaining)
                    except HTTPError as exc:
                        response = exc
                    owner.diagnostics.append({'stage': 'upstream', 'status': response.status})
                    collected = bytearray() if budget_hook is not None else None
                    with response:
                        ctype = response.headers.get('Content-Type', 'application/json')
                        self.send_response(response.status)
                        self.send_header('Content-Type', ctype)
                        self.send_header('Connection', 'close')
                        self.end_headers()
                        repairer = None
                        if proto == 'openai-responses' and 'text/event-stream' in ctype.lower():
                            from .responses_sse_repair import ResponsesSseRepairer
                            repairer = ResponsesSseRepairer()
                        reader = getattr(response, 'read1', response.read)
                        while time.time() < deadline and not getattr(response, 'closed', False):
                            block = reader(8192)
                            if not block:
                                break
                            out = repairer.feed(block) if repairer else block
                            if out:
                                if collected is not None:
                                    collected.extend(out)
                                self.wfile.write(out)
                                self.wfile.flush()
                        if repairer:
                            tail = repairer.flush()
                            if tail:
                                if collected is not None:
                                    collected.extend(tail)
                                self.wfile.write(tail)
                                self.wfile.flush()
                    if budget_hook is not None and reservation_id is not None:
                        budget_hook.after_response(reservation_id, response.status, bytes(collected or b''))
                except (OSError, ValueError, HTTPException):
                    owner.diagnostics.append({"stage": "transport", "status": "interrupted"})
                    self.close_connection = True

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
