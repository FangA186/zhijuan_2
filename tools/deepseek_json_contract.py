"""Native strict function output used only as a serialization envelope.

The function is never executed and grants no tool capability. Hermes still owns
all runs; the proxy serializes the returned fields as ordinary assistant content.
Business validation remains authoritative after provider shape enforcement.
"""
import copy
import json
import re
from functools import lru_cache
from pathlib import Path

FUNCTION_NAME = 'return_exam_json'
STRUCTURE_FUNCTION_NAME = 'return_template_structure_v1'
COMMAND_FUNCTION_NAME = 'return_workbench_command_v1'
STRICT_ROLES = ('style_advisor', 'answer_layout_reader', 'requirements_interpreter', 'requirements_reviewer', 'planner_repair', 'student_author', 'planner', 'author', 'reviewer', 'template_parser', 'template_structure_parser', 'template_structure_repair', 'template_semantic_rebind',
                'workbench_command', 'solver', 'exam_reviewer', 'template_search')


def declared_role(body):
    markers = []
    for message in body.get('messages', []):
        if message.get('role') == 'system' and isinstance(message.get('content'), str):
            markers.extend(re.findall(r'Role:\s*([A-Za-z0-9_-]+)\.', message['content']))
    return markers[0] if len(markers) == 1 and markers[0] in STRICT_ROLES else None


def model_allowed_for_role(model, role):
    return model == 'deepseek-flash' or (model == 'deepseek-v4-pro' and role in {'template_parser', 'template_structure_parser', 'template_structure_repair', 'template_semantic_rebind'})


def _function_name(role):
    return {'template_structure_parser': STRUCTURE_FUNCTION_NAME, 'template_structure_repair': STRUCTURE_FUNCTION_NAME,
            'template_semantic_rebind': 'return_native_semantic_rebind_v1',
            'workbench_command': COMMAND_FUNCTION_NAME}.get(role, FUNCTION_NAME)


def strict_schema(node):
    try:
        from tools.strict_schema_compile import compile_schema
    except ModuleNotFoundError:
        from strict_schema_compile import compile_schema
    return compile_schema(node)


@lru_cache(maxsize=4)
def output_schema(role):
    root = Path(__file__).resolve().parents[1]
    path = root / 'contracts/candidate.schema.json'
    if not path.exists():
        path = Path('/app/contracts/candidate.schema.json')
    if role == 'template_semantic_rebind':
        original = json.loads((path.parent / 'native-semantic-rebind-v1.schema.json').read_text())
        converted = strict_schema(original)
        try:
            from tools.semantic_selector_contract import preserve_patterns
        except ImportError:
            from semantic_selector_contract import preserve_patterns
        preserve_patterns(original, converted)
        selector_pattern = original['properties']['asset_semantics']['items']['properties']['selector']['pattern']
        converted['properties']['component_roles']['items']['properties']['selector']['pattern'] = selector_pattern
        return converted
    if role == 'student_author':
        return strict_schema(json.loads((path.parent / 'student-candidate.schema.json').read_text()))
    if role in {'requirements_interpreter', 'requirements_reviewer', 'planner_repair'}:
        filename = {'requirements_interpreter': 'requirements-proposal-v1.schema.json', 'requirements_reviewer': 'requirements-review-v1.schema.json', 'planner_repair': 'planner-repair-v1.schema.json'}[role]
        return strict_schema(json.loads((path.parent / filename).read_text()))
    if role in {'style_advisor', 'answer_layout_reader', 'material_image_reader', 'draft_author', 'paper_editor', 'scoring_planner', 'paper_reviewer', 'draft_layout_mapper', 'answer_author'}:
        filename = {'style_advisor': 'style-advice-v1.schema.json', 'answer_layout_reader': 'answer-template-visual-v1.schema.json', 'material_image_reader': 'material-image-reading-v1.schema.json', 'draft_author': 'draft-generation-v1.schema.json',
                    'paper_editor': 'paper-operation-v1.schema.json',
                    'scoring_planner': 'scoring-plan-v1.schema.json',
                    'paper_reviewer': 'paper-review-v1.schema.json',
                    'draft_layout_mapper': 'draft-container-binding-v1.schema.json', 'answer_author': 'teacher-answers-v1.schema.json'}[role]
        return strict_schema(json.loads((path.parent / filename).read_text()))
    if role == 'planner':
        return strict_schema(json.loads((path.parent / 'blueprint-design.schema.json').read_text()))
    if role == 'reviewer':
        return strict_schema(json.loads((path.parent / 'question-review.schema.json').read_text()))
    if role == 'template_parser':
        try:
            from tools.template_parse_mapping_schema import template_parse_mapping_schema
        except ImportError:
            from template_parse_mapping_schema import template_parse_mapping_schema
        return strict_schema(template_parse_mapping_schema())
    if role in {'template_structure_parser', 'template_structure_repair'}:
        schema = json.loads((path.parent / 'template-structure-v1.schema.json').read_text())
        converted = strict_schema(schema)
        native = schema['properties']['native_binding_proposal']['anyOf'][0]['properties']
        target = converted['properties']['native_binding_proposal']['anyOf'][0]['properties']
        if role == 'template_structure_repair':
            converted['properties']['native_binding_proposal'] = converted['properties']['native_binding_proposal']['anyOf'][0]
        return converted
    if role == 'workbench_command':
        return strict_schema(json.loads((path.parent / 'workbench-command-v1.schema.json').read_text()))
    if role not in {'planner', 'author', 'reviewer', 'solver', 'exam_reviewer', 'template_search'}:
        raise ValueError(f'Unsupported strict output role: {role}')
    candidate = strict_schema(json.loads(path.read_text()))
    definitions = candidate.pop('$defs')
    solver = strict_schema({'type': 'object', 'properties': {
        'derived_answer': {'type': 'string'},
        'selected_option_ids': {'type': 'array', 'items': {'type': 'string'}},
        'steps': {'type': 'array', 'items': {'type': 'object', 'properties': {'text': {'type': 'string'}}}},
        'status': {'type': 'string', 'enum': ['PASS', 'REVIEW']},
    }})
    if role == 'author':
        return {**candidate, '$defs': definitions}
    return solver


def prepare_strict_request(body):
    prepared = copy.deepcopy(body)
    prepared.pop('response_format', None)
    prepared.pop('stop', None)
    role = declared_role(body)
    if role is None:
        raise ValueError('Strict output request must declare a supported Hermes role')
    prepared['tools'] = [{'type': 'function', 'function': {
        'name': _function_name(role), 'description': 'Return the final requested JSON fields directly. Do not execute any action.',
        'strict': True, 'parameters': output_schema(role),
    }}]
    prepared['tool_choice'] = 'auto' if prepared.get('thinking', {}).get('type') == 'enabled' else {
        'type': 'function', 'function': {'name': _function_name(role)}}
    return prepared


def unwrap_strict_response(raw, *, require_tool=False, expected_function=FUNCTION_NAME):
    envelope = json.loads(raw)
    choices = envelope.get('choices') or []
    if not choices:
        return raw
    choice = choices[0]
    message = choice.get('message') or {}
    calls = message.get('tool_calls') or []
    if not calls and not require_tool and choice.get('finish_reason') == 'stop' and isinstance(message.get('content'), str):
        choice['message'] = {'role': 'assistant', 'content': message['content']}
        return json.dumps(envelope, ensure_ascii=False).encode()
    # Do not synthesize success for truncated, missing, or unexpected calls.
    content = ''
    diagnostic = {'call_count': len(calls), 'finish_reason': choice.get('finish_reason')}
    if choice.get('finish_reason') in {'stop', 'tool_calls'} and len(calls) == 1:
        function = calls[0].get('function') or {}
        diagnostic['expected_function'] = function.get('name') == expected_function
        diagnostic['argument_type'] = type(function.get('arguments')).__name__
        if function.get('name') == expected_function:
            try:
                value = json.loads(function['arguments'])
                diagnostic['arguments_valid_json'] = True
                diagnostic['result_is_object'] = isinstance(value, dict)
                if isinstance(value, dict):
                    content = json.dumps(value, ensure_ascii=False)
            except (ValueError, KeyError, TypeError) as exc:
                diagnostic['error_type'] = type(exc).__name__
                if isinstance(exc, json.JSONDecodeError):
                    diagnostic['error_position'] = exc.pos
                    diagnostic['argument_length'] = len(exc.doc)
                diagnostic['arguments_valid_json'] = False
    if not content:
        print(json.dumps({'strict_output_rejected': diagnostic}), flush=True)
        if diagnostic.get('error_type') == 'JSONDecodeError':
            envelope['_json_contract_error'] = 'INVALID_ARGUMENT_JSON'
    message = {'role': 'assistant', 'content': content}
    choice['message'] = message
    if content:
        choice['finish_reason'] = 'stop'
    return json.dumps(envelope, ensure_ascii=False).encode()
