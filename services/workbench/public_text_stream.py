"""Extract only complete public text-field tokens from an unfinished JSON stream."""
import json
import re


def _public_text_path(path):
    if not path or path[0] != 'public': return False
    i = 1
    while path[i:i+1] == ('children',):
        if len(path) <= i+1 or type(path[i+1]) is not int: return False
        i += 2
    tail = path[i:]
    return ((len(tail) == 3 and tail[0] == 'prompt' and type(tail[1]) is int and tail[2] == 'text')
        or (len(tail) == 5 and tail[0] == 'options' and type(tail[1]) is int
            and tail[2] == 'content' and type(tail[3]) is int and tail[4] == 'text'))


def public_text_fragments(raw):
    if not isinstance(raw, str) or len(raw) > 250_000: return []
    stack, values, index, root_started = [], {}, 0, False
    decoder = json.JSONDecoder()
    def consume_value():
        nonlocal root_started
        if not stack:
            if root_started: raise ValueError()
            root_started = True
            return ()
        frame = stack[-1]
        if frame['state'] != 'value': raise ValueError()
        if frame['kind'] == 'object': path = frame['path'] + (frame['key'],)
        else:
            path = frame['path'] + (frame['index'],)
            frame['index'] += 1
        frame['state'] = 'comma'
        return path
    try:
        while index < len(raw):
            c = raw[index]
            if c.isspace(): index += 1; continue
            if c in '{[':
                path = consume_value()
                if len(stack) >= 32 or (not stack and c != '{'): return []
                stack.append({'kind': 'object' if c == '{' else 'array', 'path': path,
                    'state': 'key' if c == '{' else 'value', 'index': 0})
                index += 1; continue
            if c in '}]':
                if not stack: return []
                frame = stack.pop()
                if (frame['kind'] == 'object') != (c == '}'): return []
                if frame['state'] not in {'key', 'value', 'comma'}: return []
                index += 1; continue
            if c == ':':
                if not stack or stack[-1]['state'] != 'colon': return []
                stack[-1]['state'] = 'value'; index += 1; continue
            if c == ',':
                if not stack or stack[-1]['state'] != 'comma': return []
                stack[-1]['state'] = 'key' if stack[-1]['kind'] == 'object' else 'value'
                index += 1; continue
            if c == '"':
                try: token, end = decoder.raw_decode(raw, index)
                except json.JSONDecodeError: break  # No unfinished string, reasoning or raw JSON is displayed.
                if stack and stack[-1]['kind'] == 'object' and stack[-1]['state'] == 'key':
                    stack[-1].update(key=token, state='colon')
                else:
                    path = consume_value()
                    if path and path[0] == 'public' and path[-1] in {'text', 'type'}:
                        if path in values: return []  # Duplicate public keys are not authoritative.
                        values[path] = token
                index = end; continue
            match = re.match(r'(?:true|false|null|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)', raw[index:])
            if not match: return []
            consume_value(); index += len(match[0])
    except (ValueError, KeyError, TypeError): return []
    return [value for path, value in values.items()
        if _public_text_path(path) and values.get(path[:-1] + ('type',)) == 'text']
