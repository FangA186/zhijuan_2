"""Repair malformed OpenAI Responses SSE streams where gateways concatenate parallel tool-call JSON."""
from copy import deepcopy
import json

_DECODER = json.JSONDecoder()


def split_concatenated_json(raw: str) -> list[str]:
    """Split '{"a":1}{"b":2}' into ['{"a":1}', '{"b":2}']; return [raw] if single or non-multi-object."""
    text = (raw or '').strip()
    if not text or not text.startswith('{'):
        return [raw]
    parts: list[str] = []
    pos, length = 0, len(text)
    while pos < length:
        while pos < length and text[pos].isspace():
            pos += 1
        if pos >= length:
            break
        try:
            obj, end = _DECODER.raw_decode(text, pos)
        except ValueError:
            return [raw]
        if not isinstance(obj, dict):
            return [raw]
        parts.append(text[pos:end])
        pos = end
    return parts if len(parts) >= 2 else [raw]


def _format_sse(event_name: str | None, payload: dict) -> bytes:
    body = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    prefix = f'event: {event_name}\n' if event_name else ''
    return f'{prefix}data: {body}\n\n'.encode('utf-8')


def _expand_output_list(items: list) -> list:
    expanded = []
    for item in items:
        if isinstance(item, dict) and item.get('type') == 'function_call':
            parts = split_concatenated_json(item.get('arguments') or '')
            if len(parts) > 1:
                base_id = str(item.get('id') or 'fc')
                base_call = str(item.get('call_id') or base_id)
                for idx, arg_str in enumerate(parts):
                    clone = deepcopy(item)
                    if idx > 0:
                        clone['id'] = f'{base_id}_{idx}'
                        clone['call_id'] = f'{base_call}_{idx}'
                    clone['arguments'] = arg_str
                    expanded.append(clone)
                continue
        expanded.append(item)
    return expanded


class ResponsesSseRepairer:
    """Streaming SSE normalizer that splits concatenated function_call arguments into valid items."""

    def __init__(self):
        self._buf = ''
        self._offset = 0
        self._held: dict[int, dict] = {}

    def _emit_held(self, orig_idx: int, final_item: dict | None = None) -> bytes:
        state = self._held.pop(orig_idx, None)
        if not state:
            return b''
        item = deepcopy(final_item if isinstance(final_item, dict) else state['item'])
        raw_args = item.get('arguments') or state.get('done_args') or state.get('delta_buf') or ''
        parts = split_concatenated_json(raw_args)
        base_id = str(item.get('id') or f'fc_{orig_idx}')
        base_call = str(item.get('call_id') or base_id)
        out = bytearray()
        for i, arg_str in enumerate(parts):
            idx = orig_idx + self._offset + i
            cur = deepcopy(item)
            if i > 0:
                cur['id'] = f'{base_id}_{i}'
                cur['call_id'] = f'{base_call}_{i}'
            added_item = {**cur, 'arguments': ''}
            done_item = {**cur, 'arguments': arg_str}
            out.extend(_format_sse('response.output_item.added', {
                'type': 'response.output_item.added', 'output_index': idx, 'item': added_item,
            }))
            if arg_str:
                out.extend(_format_sse('response.function_call_arguments.delta', {
                    'type': 'response.function_call_arguments.delta',
                    'item_id': cur['id'], 'output_index': idx, 'delta': arg_str,
                }))
            out.extend(_format_sse('response.function_call_arguments.done', {
                'type': 'response.function_call_arguments.done',
                'item_id': cur['id'], 'output_index': idx, 'arguments': arg_str,
            }))
            out.extend(_format_sse('response.output_item.done', {
                'type': 'response.output_item.done', 'output_index': idx, 'item': done_item,
            }))
        self._offset += len(parts) - 1
        return bytes(out)

    def _handle_frame(self, frame: str) -> bytes:
        event_name = None
        data_lines = []
        for line in frame.splitlines():
            if line.startswith('event:'):
                event_name = line[6:].strip()
            elif line.startswith('data:'):
                data_lines.append(line[5:].lstrip())
        if not data_lines:
            return (frame + '\n\n').encode('utf-8')
        raw_data = '\n'.join(data_lines)
        if raw_data == '[DONE]':
            return (frame + '\n\n').encode('utf-8')
        try:
            payload = json.loads(raw_data)
        except ValueError:
            return (frame + '\n\n').encode('utf-8')
        if not isinstance(payload, dict):
            return (frame + '\n\n').encode('utf-8')

        etype = payload.get('type') or event_name
        orig_idx = payload.get('output_index')
        if etype == 'response.output_item.added' and isinstance(orig_idx, int):
            item = payload.get('item')
            if isinstance(item, dict) and item.get('type') == 'function_call':
                self._held[orig_idx] = {'item': deepcopy(item), 'delta_buf': item.get('arguments') or '', 'done_args': ''}
                return b''
        if etype == 'response.function_call_arguments.delta' and orig_idx in self._held:
            self._held[orig_idx]['delta_buf'] += str(payload.get('delta') or '')
            return b''
        if etype == 'response.function_call_arguments.done' and orig_idx in self._held:
            self._held[orig_idx]['done_args'] = str(payload.get('arguments') or '')
            return b''
        if etype == 'response.output_item.done' and orig_idx in self._held:
            return self._emit_held(orig_idx, payload.get('item'))
        if etype == 'response.completed' and isinstance(payload.get('response'), dict):
            out = bytearray()
            for pending in sorted(list(self._held)):
                out.extend(self._emit_held(pending))
            resp = payload['response']
            if isinstance(resp.get('output'), list):
                resp['output'] = _expand_output_list(resp['output'])
            out.extend(_format_sse(event_name, payload))
            return bytes(out)
        if isinstance(orig_idx, int) and self._offset:
            payload['output_index'] = orig_idx + self._offset
            return _format_sse(event_name, payload)
        return (frame + '\n\n').encode('utf-8')

    def feed(self, chunk: bytes) -> bytes:
        self._buf += chunk.decode('utf-8', errors='replace').replace('\r\n', '\n')
        out = bytearray()
        while '\n\n' in self._buf:
            frame, self._buf = self._buf.split('\n\n', 1)
            if frame.strip():
                out.extend(self._handle_frame(frame))
        return bytes(out)

    def flush(self) -> bytes:
        out = bytearray()
        if self._buf.strip():
            out.extend(self._handle_frame(self._buf))
            self._buf = ''
        for pending in sorted(list(self._held)):
            out.extend(self._emit_held(pending))
        return bytes(out)
