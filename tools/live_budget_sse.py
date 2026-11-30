"""Bounded, content-free diagnostics and fail-closed Responses SSE decoding."""
from __future__ import annotations
import json

try:
    from tools.live_budget_responses import public_stream_event, stream_event_metadata
    from tools.live_budget_http_diagnostics import capture_error, safe_transport, body_kind, observe_gateway_error
except ModuleNotFoundError:
    from live_budget_responses import public_stream_event, stream_event_metadata
    from live_budget_http_diagnostics import capture_error, safe_transport, body_kind, observe_gateway_error

TERMINALS = {'response.completed', 'response.failed', 'response.incomplete'}
EVENT_TYPES = TERMINALS | {'error', 'response.created', 'response.in_progress',
    'response.output_item.added', 'response.output_item.done', 'response.content_part.added',
    'response.content_part.done', 'response.output_text.delta', 'response.output_text.done',
    'response.refusal.delta', 'response.refusal.done', 'response.reasoning_summary_part.added',
    'response.reasoning_summary_part.done', 'response.reasoning_summary_text.delta',
    'response.reasoning_summary_text.done', 'response.reasoning.delta', 'response.reasoning.done',
    'response.function_call_arguments.delta', 'response.function_call_arguments.done'}
REASONS = {'invalid_json', 'invalid_utf8', 'non_object_event', 'missing_event_type',
           'invalid_terminal_response', 'invalid_terminal_status', 'duplicate_terminal',
           'frame_too_large', 'missing_terminal', 'terminal_not_completed', 'transport_error', 'http_error',
           'provider_error_event', 'unsupported_event_type', 'non_sse_content_type'}
MAX_FRAME_BYTES = 8 * 1024 * 1024
PROTOCOL_ERROR = (b'event: error\ndata: {"type":"error","error":{"type":"protocol_error",'
                  b'"code":"invalid_provider_event","message":"Provider stream protocol error"}}\n\n')


def mark_protocol_error(diagnostics, reason):
    reason = reason if reason in REASONS else 'non_object_event'
    diagnostics['protocol_error_count'] = diagnostics.get('protocol_error_count', 0) + 1
    diagnostics.setdefault('protocol_error_reason', reason)
    diagnostics['protocol_error'] = True
    if diagnostics.get('protocol_error_emitted'):
        return b''
    diagnostics['protocol_error_emitted'] = True
    return PROTOCOL_ERROR


def safe_diagnostics(diagnostics, fallback=None):
    """Only constants, whitelisted event labels and integer counters enter logs."""
    reason = diagnostics.get('protocol_error_reason', fallback)
    last = diagnostics.get('last_event_type')
    terminal = diagnostics.get('terminal_event')
    return {'reason': reason if reason in REASONS else 'missing_terminal',
            'frames': int(diagnostics.get('frame_count', 0)),
            'bytes': int(diagnostics.get('byte_count', 0)),
            'protocol_errors': int(diagnostics.get('protocol_error_count', 0)),
            'last_event_type': last if last in EVENT_TYPES else 'unrecognized',
            'terminal_event': terminal if terminal in TERMINALS else None, **safe_transport(diagnostics)}


def encode_public_sse_frame(frame, diagnostics):
    diagnostics['frame_count'] = diagnostics.get('frame_count', 0) + 1
    size = sum(len(line) for line in frame)
    diagnostics['byte_count'] = diagnostics.get('byte_count', 0) + size
    if size > MAX_FRAME_BYTES:
        return mark_protocol_error(diagnostics, 'frame_too_large')
    data = [line[5:].removesuffix(b'\n').removesuffix(b'\r').removeprefix(b' ')
            for line in frame if line.startswith(b'data:')]
    if not data:
        return b''
    raw = b'\n'.join(data)
    if raw == b'[DONE]':
        diagnostics['done_marker'] = True
        return b'data: [DONE]\n\n'
    try:
        event = json.loads(raw)
    except UnicodeDecodeError:
        diagnostics.setdefault('error_body_kind', 'invalid_utf8')
        return mark_protocol_error(diagnostics, 'invalid_utf8')
    except (ValueError, TypeError):
        diagnostics.setdefault('error_body_kind', body_kind(raw))
        observe_gateway_error(raw, diagnostics)
        return mark_protocol_error(diagnostics, 'invalid_json')
    if not isinstance(event, dict):
        return mark_protocol_error(diagnostics, 'non_object_event')
    name = event.get('type')
    if not isinstance(name, str) or not name:
        capture_error(event, diagnostics)
        return mark_protocol_error(diagnostics, 'provider_error_event' if 'error' in event else 'missing_event_type')
    diagnostics['last_event_type'] = name if name in EVENT_TYPES else 'unrecognized'
    if name.startswith('response.reasoning'):
        diagnostics['ignored_event_count'] = diagnostics.get('ignored_event_count', 0) + 1
        diagnostics['ignored_event_family'] = 'reasoning'
        return b''
    if name == 'error' or name == 'response.error' or name.startswith('error.') or name.endswith('.error'):
        capture_error(event, diagnostics)
        return mark_protocol_error(diagnostics, 'provider_error_event')
    if name not in EVENT_TYPES:
        # Forward compatibility is separate from permission to expose content.
        # Ignored extensions cannot supply terminal status, usage or output.
        diagnostics['ignored_event_count'] = diagnostics.get('ignored_event_count', 0) + 1
        diagnostics['ignored_event_family'] = 'response_extension' if name.startswith('response.') else 'other'
        return b''
    capture_error(event, diagnostics)
    capture_error(event.get('response'), diagnostics)
    if name in TERMINALS:
        response = event.get('response')
        if not isinstance(response, dict):
            return mark_protocol_error(diagnostics, 'invalid_terminal_response')
        if response.get('status') not in (None, name.split('.')[1]):
            return mark_protocol_error(diagnostics, 'invalid_terminal_status')
        if diagnostics.get('terminal_event'):
            return mark_protocol_error(diagnostics, 'duplicate_terminal')
    stream_event_metadata(event, diagnostics)
    # Continue consuming accounting data after corruption, but never forward a
    # later completed event or partial result that could make Hermes succeed.
    if diagnostics.get('protocol_error'):
        return b''
    public = public_stream_event(event)
    if public is None:
        return b''
    try:
        return b'data: ' + json.dumps(public, ensure_ascii=False).encode() + b'\n\n'
    except UnicodeEncodeError:
        return mark_protocol_error(diagnostics, 'invalid_utf8')
