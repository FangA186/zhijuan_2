"""Legacy Chat Completions decoder retained for older offline fixtures."""
import json

try:
    from tools.deepseek_json_contract import FUNCTION_NAME
except ModuleNotFoundError:
    from deepseek_json_contract import FUNCTION_NAME


def output_chunks(lines, diagnostics=None, expected_function=FUNCTION_NAME, require_function=False):
    diagnostics = diagnostics if diagnostics is not None else {}
    arguments, name, finished, has_content = '', '', False, False
    content = ''
    usage, model, request_id = {}, None, None
    for line in lines:
        line = line.decode() if isinstance(line, bytes) else line
        if not line.startswith('data:'):
            continue
        raw = line[5:].strip()
        if raw == '[DONE]':
            diagnostics['stream_done'] = True
            break
        event = json.loads(raw)
        diagnostics['frames'] = diagnostics.get('frames', 0) + 1
        if event.get('error'):
            raise ValueError('provider_stream_error')
        request_id, model = event.get('id', request_id), event.get('model', model)
        if isinstance(event.get('usage'), dict):
            usage = event['usage']
            diagnostics['usage'] = usage
        diagnostics['provider_model'] = model
        diagnostics['provider_request_id'] = request_id
        for choice in event.get('choices', []):
            if choice.get('index', 0) != 0:
                raise ValueError('multiple_choices')
            delta = choice.get('delta') or {}
            diagnostics['delta_fields'] = sorted(set(diagnostics.get('delta_fields', [])) | set(delta))
            # Keep reasoning out of the public JSON response.
            if delta.get('content'):
                has_content = True
                content += delta['content']
                diagnostics['content_characters'] = len(content)
            for call in delta.get('tool_calls') or []:
                if call.get('index', 0) != 0:
                    raise ValueError('multiple_functions')
                function = call.get('function') or {}
                name += function.get('name') or ''
                text = function.get('arguments') or ''
                if text:
                    if name != expected_function:
                        raise ValueError('unexpected_function')
                    arguments += text
                    diagnostics['argument_characters'] = len(arguments)
            if choice.get('finish_reason'):
                diagnostics['finish_reason'] = choice['finish_reason']
                if choice['finish_reason'] == 'length':
                    continue
                if choice['finish_reason'] not in {'stop', 'tool_calls'}:
                    raise ValueError('incomplete_output')
                finished = True
    if diagnostics.get('finish_reason') == 'length':
        diagnostics['content_json_valid'] = None
        raise ValueError('incomplete_output')
    if name and name != expected_function:
        raise ValueError('unexpected_function')
    if not finished or (name != expected_function and not (not require_function and not name and has_content)):
        raise ValueError('invalid_output')
    if name and has_content:
        raise ValueError('invalid_output')
    final_content = arguments if name else content
    try:
        parsed = json.loads(final_content)
    except (ValueError, TypeError):
        diagnostics['content_json_valid'] = False
        raise ValueError('invalid_output') from None
    if not isinstance(parsed, dict):
        diagnostics['content_json_valid'] = False
        raise ValueError('invalid_output')
    diagnostics['content_json_valid'] = True
    yield {'id': request_id, 'model': model, 'object': 'chat.completion.chunk',
           'choices': [{'index': 0, 'delta': {'content': final_content}, 'finish_reason': None}]}
    yield {'id': request_id, 'model': model, 'object': 'chat.completion.chunk', 'usage': usage,
           'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]}
