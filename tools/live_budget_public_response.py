"""Explicit public Responses projection; no prompts, reasoning or provider errors."""
from __future__ import annotations


def _select(value, keys):
    return {key: value[key] for key in keys if key in value
            and isinstance(value[key], (str, int, float, bool, type(None)))} if isinstance(value, dict) else {}


def _part(value):
    if not isinstance(value, dict) or value.get('type') not in {'output_text', 'refusal'}:
        return None
    return _select(value, ('type', 'text', 'refusal'))


def _item(value):
    if not isinstance(value, dict) or value.get('type') == 'reasoning':
        return None
    if value.get('type') == 'message':
        result = _select(value, ('id', 'type', 'status', 'role'))
        content = value.get('content')
        result['content'] = [part for entry in content if (part := _part(entry)) is not None] \
            if isinstance(content, list) else []
        return result
    if value.get('type') == 'function_call':
        return _select(value, ('id', 'type', 'status', 'name', 'arguments', 'call_id'))
    return None


def public_response(payload):
    result = _select(payload, ('id', 'object', 'created_at', 'status', 'model'))
    output = payload.get('output')
    if isinstance(output, list):
        result['output'] = [item for entry in output if (item := _item(entry)) is not None]
    usage = payload.get('usage')
    if isinstance(usage, dict):
        result['usage'] = _select(usage, ('input_tokens', 'output_tokens', 'total_tokens'))
        for key, detail in (('input_tokens_details', 'cached_tokens'), ('output_tokens_details', 'reasoning_tokens')):
            if isinstance(usage.get(key), dict):
                result['usage'][key] = _select(usage[key], (detail,))
    details = payload.get('incomplete_details')
    if isinstance(details, dict) and details.get('reason') in {'max_output_tokens', 'content_filter'}:
        result['incomplete_details'] = {'reason': details['reason']}
    if payload.get('error'):
        result['error'] = {'code': 'provider_response_failed', 'message': 'Provider response failed'}
    return result


def public_stream_event(event):
    name = event.get('type', '')
    if name.startswith('response.reasoning'):
        return None
    result = _select(event, ('type', 'sequence_number', 'output_index', 'content_index', 'item_id'))
    if 'response' in event:
        response = event.get('response')
        if isinstance(response, dict):
            result['response'] = public_response(response)
    if name in {'response.output_item.added', 'response.output_item.done'}:
        item = _item(event.get('item'))
        if item is None:
            return None
        result['item'] = item
    if name in {'response.content_part.added', 'response.content_part.done'}:
        part = _part(event.get('part'))
        if part is None:
            return None
        result['part'] = part
    if name in {'response.output_text.delta', 'response.output_text.done',
                'response.refusal.delta', 'response.refusal.done',
                'response.function_call_arguments.delta', 'response.function_call_arguments.done'}:
        result.update(_select(event, ('delta', 'text', 'refusal', 'arguments', 'name')))
    return result
