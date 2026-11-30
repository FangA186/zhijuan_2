"""Complete only unknown template fields; keep teacher-owned structure immutable."""
from copy import deepcopy
from services.workbench.structures import validate_structure
from services.workbench.template_binding import _SOURCE_KIND_MAP, _SUPPORTED_LEAF_KINDS, project_structure
from services.exam.template_structure import safe_template_structure


def leaves(structure):
    def walk(items):
        for item in items:
            if item.get('children'):
                yield from walk(item['children'])
            else:
                yield item
    for section in structure['sections']:
        yield from walk(section['questions'])


def missing_fields(structure):
    result = []
    for item in leaves(structure):
        kind = item.get('kind')
        fields = []
        if _SOURCE_KIND_MAP.get(kind, kind) not in _SUPPORTED_LEAF_KINDS:
            fields.append('kind')
        if item.get('score_x100') is None:
            fields.append('score_x100')
        if fields:
            result.append({'question_id': item['id'], 'fields': fields,
                           'source_kind': kind, 'score_x100': item.get('score_x100')})
    return result


def _derive_scores(structure, expected_total):
    """Derive missing aggregates from complete leaves, preserving every known value."""
    def question(item):
        if item.get('children'):
            total = sum(question(child) for child in item['children'])
            if item.get('score_x100') is None:
                item['score_x100'] = total
        return item['score_x100']

    for section in structure['sections']:
        total = sum(question(item) for item in section['questions'])
        if section.get('score_x100') is None:
            section['score_x100'] = total
    total = sum(section['score_x100'] for section in structure['sections'])
    if expected_total is not None:
        if isinstance(expected_total, bool) or not isinstance(expected_total, int) or expected_total < 1:
            raise ValueError('教师确认总分无效')
        if total != expected_total:
            raise ValueError('补齐分值合计与教师确认总分不一致')
    if structure['header'].get('total_score_x100') is None:
        structure['header']['total_score_x100'] = total


def apply_completion(structure, proposal, *, expected_total_score_x100=None):
    """The model returns resolutions, never replacement source content or new questions."""
    from services.blueprint.planner import VALIDATOR
    errors = list(VALIDATOR.iter_errors(proposal))
    if errors:
        raise ValueError('模板补齐输出格式无效')
    if proposal['conflicts'] or proposal['slots']:
        raise ValueError('模板补齐存在约束冲突或意外题目设计')
    expected = {item['question_id']: item for item in missing_fields(structure)}
    rows = proposal.get('template_completion') or []
    if len(rows) != len(expected) or {r['question_id'] for r in rows} != set(expected):
        raise ValueError('模板补齐缺题、重复或新增了题目')
    result = deepcopy(structure)
    by_id = {item['id']: item for item in leaves(result)}
    for row in rows:
        item = by_id[row['question_id']]
        fields = expected[item['id']]['fields']
        kind = _SOURCE_KIND_MAP.get(item['kind'], item['kind'])
        if 'kind' not in fields and row['kind'] != kind:
            raise ValueError('模板补齐不得改变已知题型')
        if 'score_x100' not in fields and row['score_x100'] != item['score_x100']:
            raise ValueError('模板补齐不得改变已知分值')
        for field in fields:
            item[field] = row[field]
    _derive_scores(result, expected_total_score_x100)
    # Unresolved notes about already-known inferred values remain visible to the teacher.
    resolved = {f"{qid}.{field}" for qid, row in expected.items() for field in row['fields']}
    if structure['header'].get('total_score_x100') is None:
        resolved.add('header.total_score_x100')
    if any(section.get('score_x100') is None for section in structure['sections']):
        resolved.add('sections[].score_x100')
    if any(item.get('score_x100') is None for item in leaves(structure)):
        resolved.add('sections[].questions[].score_x100')
    result['unresolved'] = [x for x in result.get('unresolved', []) if x['field'] not in resolved]
    validate_structure(result)
    projected, _ = project_structure(result)
    safe_template_structure(projected)
    return result


def teacher_requirements(session):
    texts = []
    for message in session.get('messages', []):
        message_id = str(message.get('id', ''))
        if message.get('role') != 'user' or (
                message_id.startswith('guidance:') and message_id.endswith(':template-completion')):
            continue
        if message.get('text'):
            from .file_references import without_reference_labels
            effective = (session.get('state', {}).get('message_text_revisions') or {}).get(message_id, message['text'])
            texts.append(without_reference_labels(effective, message.get('file_references')))
    requirements = '\n'.join(dict.fromkeys(texts))
    if len(requirements) > 4000:
        raise ValueError('本次命题要求超过4000字符，请精简后确认')
    return requirements


def queue_completion(repo, session, command_id, args, teacher_text):
    source = session.get('structure') or session['state'].get('structure')
    validate_structure(source)
    request = {'structure': deepcopy(source), 'args': deepcopy(args), 'teacher_text': teacher_text,
               'requirements': teacher_requirements(session)}
    changes = request['args']['changes']
    changes['additional_prompt'] = request['requirements']
    message_id = command_id + ':template-completion'
    snapshot = repo.admit_message(session['session_id'], session['version'], message_id,
        '确认要求并继续生成；先由规划AI补齐参考模板缺失题型和分值，保留已知结构。',
        'teacher', template_completion=request)
    return snapshot
