"""Content-free transport phases and bounded provider error classification."""
import json

try:
    from tools.live_budget_upstream import safe_provider_token
except ModuleNotFoundError:
    from live_budget_upstream import safe_provider_token

PHASES = {'before_open', 'headers_received', 'stream_reading', 'stream_consumed',
          'non_sse_response', 'http_error', 'settlement'}
CONTENT_TYPES = {'text/event-stream', 'application/json', 'text/html', 'text/plain', 'missing', 'other'}
ERROR_CODES = {'invalid_json_schema', 'invalid_request_error', 'context_length_exceeded',
               'unsupported_parameter', 'invalid_image', 'image_parse_error', 'request_too_large',
               'model_not_found', 'rate_limit_exceeded', 'insufficient_quota', 'insufficient_balance',
               'quota_exceeded', 'balance_insufficient', 'billing_not_active', 'account_deactivated',
               'forbidden', 'authentication_error', 'permission_denied', 'server_error',
               'invalid_value', 'unsupported_value', 'invalid_api_key'}
ERROR_PARAMS = {'max_output_tokens', 'model', 'input', 'text.format', 'text.format.schema', 'reasoning.effort'}
BODY_KINDS = {'empty', 'json_like', 'html_like', 'plain_text', 'invalid_utf8'}
MAX_ERROR_BYTES = 8192


def body_kind(raw):
    try:
        prefix = raw.decode('utf-8')[:128].lstrip()
    except UnicodeDecodeError:
        return 'invalid_utf8'
    if not raw.strip():
        return 'empty'
    if prefix.lower().startswith(('<html', '<!doctype html', '<?xml')):
        return 'html_like'
    if prefix.startswith('[ERROR]'):
        return 'plain_text'
    return 'json_like' if prefix.startswith(('{', '[')) else 'plain_text'


def observe_gateway_error(raw, diagnostics):
    if not raw.startswith(b'[ERROR]'):
        return
    diagnostics['observed_gateway_error'] = True
    if len(raw) > MAX_ERROR_BYTES:
        return
    try:
        payload = json.loads(raw[len(b'[ERROR]'):].lstrip())
    except (ValueError, TypeError):
        return
    if isinstance(payload, dict) and isinstance(payload.get('error'), dict):
        capture_error(payload, diagnostics)


def capture_error(payload, diagnostics):
    """Only enumerated provider labels; even token-shaped unknown values are hidden."""
    if not isinstance(payload, dict):
        return
    details = payload.get('error')
    if not isinstance(details, dict):
        details = payload if payload.get('type') == 'error' else None
    if details is None:
        return
    param = details.get('param')
    diagnostics['provider_error_param'] = param if isinstance(param, str) and param in ERROR_PARAMS else None if param is None else 'unrecognized'
    for name in ('code', 'type'):
        value = details.get(name)
        diagnostics['provider_error_' + name] = value if isinstance(value, str) and value in ERROR_CODES else 'unrecognized'


def capture_headers(response, diagnostics):
    status = getattr(response, 'status', None)
    if status is None:
        status = getattr(response, 'code', None)
    diagnostics['http_status'] = status if isinstance(status, int) and not isinstance(status, bool) and 100 <= status <= 599 else None
    headers = getattr(response, 'headers', None)
    content_type = headers.get('Content-Type', '') if headers is not None else ''
    mime = content_type.split(';', 1)[0].strip().lower() if isinstance(content_type, str) else ''
    if mime.endswith('+json'):
        mime = 'application/json'
    diagnostics['content_type'] = mime if mime in CONTENT_TYPES else 'missing' if not mime else 'other'
    for name in ('x-request-id', 'cf-ray'):
        diagnostics[name.replace('-', '_')] = safe_provider_token(headers.get(name) if headers is not None else None)


def read_bounded_error(response, diagnostics):
    try:
        raw = response.read(MAX_ERROR_BYTES + 1)
    except Exception:
        diagnostics['provider_error_code'] = 'unrecognized'
        diagnostics['error_body_read_failed'] = True
        return
    diagnostics['byte_count'] = diagnostics.get('byte_count', 0) + len(raw)
    diagnostics['error_body_kind'] = body_kind(raw)
    diagnostics['error_body_truncated'] = len(raw) > MAX_ERROR_BYTES
    if len(raw) > MAX_ERROR_BYTES:
        diagnostics['provider_error_code'] = 'unrecognized'
        return
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        return
    capture_error(payload, diagnostics)


def safe_transport(diagnostics):
    phase = diagnostics.get('phase')
    content = diagnostics.get('content_type')
    return {'phase': phase if phase in PHASES else 'before_open',
            'prepared_bytes': diagnostics.get('prepared_bytes', 0),
            'body_kind': diagnostics.get('error_body_kind') if diagnostics.get('error_body_kind') in BODY_KINDS else None,
            'observed_gateway_error': diagnostics.get('observed_gateway_error') is True,
            'error_body_truncated': diagnostics.get('error_body_truncated') is True,
            'ignored_events': int(diagnostics.get('ignored_event_count', 0)),
            'ignored_event_family': diagnostics.get('ignored_event_family') if diagnostics.get('ignored_event_family') in {'reasoning', 'response_extension', 'other'} else None,
            'http_status': diagnostics.get('http_status'),
            'content_type': content if content in CONTENT_TYPES else 'missing',
            'x_request_id': safe_provider_token(diagnostics.get('x_request_id')),
            'cf_ray': safe_provider_token(diagnostics.get('cf_ray')),
            'provider_error_param': diagnostics.get('provider_error_param') if diagnostics.get('provider_error_param') in ERROR_PARAMS else None if diagnostics.get('provider_error_param') is None else 'unrecognized',
            'provider_error_code': diagnostics.get('provider_error_code') if diagnostics.get('provider_error_code') in ERROR_CODES else 'unrecognized',
            'provider_error_type': diagnostics.get('provider_error_type') if diagnostics.get('provider_error_type') in ERROR_CODES else 'unrecognized'}


def public_rejection_payload(known, status=None, error_code=None, error_type=None):
    """Build a secret-free HTTP 502 error body preserving allowlisted rejection codes."""
    body = {'error': 'upstream_rejected' if known else 'upstream_result_unknown'}
    if known:
        if isinstance(status, int) and not isinstance(status, bool) and 400 <= status <= 599:
            body['upstream_status'] = status
        if isinstance(error_code, str) and error_code in ERROR_CODES:
            body['provider_error_code'] = error_code
        if isinstance(error_type, str) and error_type in ERROR_CODES:
            body['provider_error_type'] = error_type
    return json.dumps(body).encode()


def phase_log(diagnostics, reservation, phase):
    diagnostics['phase'] = phase
    print(json.dumps({'event': 'responses_transport_phase', 'reservation': reservation,
                      **safe_transport(diagnostics), 'frames': diagnostics.get('frame_count', 0),
                      'bytes': diagnostics.get('byte_count', 0)}), flush=True)
