"""Narrow canonical schemas using finite task facts; never trust a supplied schema."""
import copy
import json
try:
    from tools.deepseek_json_contract import output_schema
except ModuleNotFoundError:
    from deepseek_json_contract import output_schema


def unwrap_input(value):
    for _ in range(8):
        if (not isinstance(value, dict) or 'input' not in value
                or set(value) - {'input', 'skill_name', 'skill_instructions'}):
            return value
        value = value['input']
    raise ValueError('OUTPUT_SCOPE_ENVELOPE_TOO_DEEP')


def input_context(body):
    raw = body.get('input', body.get('messages'))
    texts = [raw] if isinstance(raw, str) else []
    if isinstance(raw, list):
        for message in raw:
            if not isinstance(message, dict) or message.get('role') != 'user':
                continue
            content = message.get('content')
            if isinstance(content, str):
                texts.append(content)
            elif isinstance(content, list):
                texts.extend(part.get('text') for part in content if isinstance(part, dict)
                             and part.get('type') in {'text', 'input_text'})
    contexts = []
    for text in texts:
        if not isinstance(text, str): continue
        try: value = json.loads(text)
        except (ValueError, TypeError): continue
        value = unwrap_input(value)
        if isinstance(value, dict) and any(key in value for key in
                ('source_page_contract', 'fields_to_complete', 'expected_top_level_slot_ids', 'native_student_contract')):
            contexts.append(value)
    if len(contexts) > 1:
        raise ValueError('OUTPUT_SCOPE_AMBIGUOUS')
    return contexts[0] if contexts else {}


def identities(values):
    if (not isinstance(values, list) or not 1 <= len(values) <= 1000
            or any(not isinstance(v, str) or not 1 <= len(v) <= 160 for v in values)
            or len(set(values)) != len(values)):
        raise ValueError('OUTPUT_SCOPE_IDENTITIES_INVALID')
    return values


def schema_for_input(role, context, *, base_schema=None):
    schema = copy.deepcopy(output_schema(role) if base_schema is None else base_schema)
    context = unwrap_input(context)
    if not isinstance(context, dict): return schema
    if role == 'student_author' and context.get('native_student_contract') is True:
        try:
            from tools.native_student_schema import native_student_schema
        except ModuleNotFoundError:
            from native_student_schema import native_student_schema
        return native_student_schema(schema, context)
    if role == 'planner' and context.get('phase') in {'template_completion', 'blueprint_design'}:
        completion = context['phase'] == 'template_completion'
        if completion:
            rows = context.get('fields_to_complete')
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise ValueError('OUTPUT_SCOPE_IDENTITIES_INVALID')
            ids = identities([row.get('question_id') for row in rows])
        else:
            ids = identities(context.get('expected_top_level_slot_ids'))
        target, empty, field = ('template_completion', 'slots', 'question_id') if completion else ('slots', 'template_completion', 'slot_id')
        array = schema['properties'][target]
        array.update(minItems=len(ids), maxItems=len(ids))
        array['items']['properties'][field]['enum'] = ids
        schema['properties'][empty]['maxItems'] = 0
    if role in {'template_structure_parser', 'template_structure_repair'} and 'source_page_contract' in context:
        contract = context['source_page_contract']
        if not isinstance(contract, dict): raise ValueError('OUTPUT_SCOPE_PAGES_INVALID')
        pages = contract.get('allowed_pages')
        if (not isinstance(pages, list) or len(pages) > 1000
                or any(type(p) is not int or p < 1 for p in pages) or len(set(pages)) != len(pages)):
            raise ValueError('OUTPUT_SCOPE_PAGES_INVALID')
        def visit(node):
            if isinstance(node, dict):
                source_pages = (node.get('properties') or {}).get('source_pages')
                if source_pages:
                    if pages: source_pages['items']['enum'] = pages
                    else: source_pages['maxItems'] = 0
                for value in node.values(): visit(value)
            elif isinstance(node, list):
                for value in node: visit(value)
        visit(schema)
        tid = context.get('template_id')
        if isinstance(tid, str) and 0 < len(tid) <= 160:
            schema['properties']['template_id']['enum'] = [tid]
    if role in {'template_structure_parser', 'template_structure_repair'}:
        try:
            from tools.reference_visual_schema import add_visual_readings
        except ModuleNotFoundError:
            from reference_visual_schema import add_visual_readings
        schema = add_visual_readings(schema, context)
    return schema


def difficulty_review_schema(schema, context):
    """Constrain a difficulty-only review to the authorized paper node IDs."""
    ids = identities(unwrap_input(context)['top_level_question_ids'])
    result = copy.deepcopy(schema)
    assessments = result['properties']['difficulty_assessments']
    assessments['maxItems'] = len(ids)
    assessments['items']['properties']['node_id']['enum'] = ids
    return result


def paper_response_schema(schema, context):
    """Require bounded response checks only for requests carrying a trusted scope."""
    from pathlib import Path
    scope = unwrap_input(context).get('answerability')
    if not scope:
        return schema
    ids = identities(scope['question_ids'])
    path = Path(__file__).resolve().parents[1] / 'contracts' / 'paper-response-checks-v1.schema.json'
    checks = json.loads(path.read_text(encoding='utf-8'))
    checks.update(minItems=len(ids), maxItems=len(ids))
    checks['items']['properties']['node_id']['enum'] = ids
    result = copy.deepcopy(schema)
    result['required'].append('response_checks')
    result['properties']['response_checks'] = checks
    return result
