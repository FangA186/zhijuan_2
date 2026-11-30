"""Source-proven numbering for individual public components, without source prose."""
import re
from .native_printed_labels import MAIN, SUB, CIRCLED, PROJECT, STRUCTURAL_MARKERS, identity, CHINESE_MAIN


def compile_numbering_role(source_text, label_owner_id, structure_question_map):
    owner = structure_question_map.get(label_owner_id)
    if not isinstance(owner, dict):
        raise ValueError('NATIVE_NUMBERING_OWNER_INVALID')
    wanted = identity(owner.get('number_label'))
    if wanted is None:
        return None
    match = {'main': MAIN, 'sub': SUB, 'circled': CIRCLED, 'project': PROJECT}[wanted[0]].match(source_text)
    if match is None and wanted[0]=='main' and owner.get('children'):
        match = CHINESE_MAIN.match(source_text)
    if match is None or identity(match[1]) != wanted:
        return None
    if wanted[0] in {'circled', 'project'}: role = wanted[0]
    elif wanted[0] == 'main': role = 'composite' if owner.get('children') else 'main'
    else: role = 'subquestion'
    return {'role': role, 'label_owner_id': label_owner_id,
            'identity': list(wanted), 'source_prefix': match[1]}


def _validated_role(role):
    if not isinstance(role, dict) or role.get('role') not in {'main', 'composite', 'subquestion', 'circled', 'project'}:
        raise ValueError('NATIVE_NUMBERING_ROLE_INVALID')
    wanted = role.get('identity')
    prefix = role.get('source_prefix')
    expected = role['role'] if role['role'] in {'circled','project'} else 'sub' if role['role'] == 'subquestion' else 'main'
    if (not isinstance(wanted, (list, tuple)) or len(wanted) != 2
            or wanted[0] != expected or identity(prefix) != tuple(wanted)
            or not isinstance(role.get('label_owner_id'), str)):
        raise ValueError('NATIVE_NUMBERING_ROLE_INVALID')
    return tuple(wanted)


def check_generated_numbering(text, role):
    """Return body text; only a redundant identical printed label may be removed.

    Decimal arithmetic and quoted or embedded labels are ordinary body content.
    A different leading question label requires a candidate revision.
    """
    wanted = _validated_role(role)
    if re.match(r'^\s*【[^】]{1,40}】\s*[（(]\d{1,2}[）)]', text) and SUB.match(text) is None:
        raise ValueError('NATIVE_GENERATED_NUMBERING_CONFLICT')
    for kind, pattern in (('main', MAIN), ('main', CHINESE_MAIN), ('sub', SUB), ('circled', CIRCLED), ('project', PROJECT)):
        match = pattern.match(text)
        if match is None:
            continue
        if any(match[1].lstrip().startswith(marker) and not role['source_prefix'].lstrip().startswith(marker)
               for marker in STRUCTURAL_MARKERS):
            raise ValueError('NATIVE_GENERATED_NUMBERING_CONFLICT')
        if identity(match[1]) != wanted:
            raise ValueError('NATIVE_GENERATED_NUMBERING_CONFLICT')
        body = text[match.end():]
        if not body.strip():
            raise ValueError('NATIVE_GENERATED_NUMBERING_BODY_REQUIRED')
        # A second prefix is not body-only authoring and must not be hidden.
        if MAIN.match(body) or SUB.match(body) or CIRCLED.match(body) or PROJECT.match(body):
            raise ValueError('NATIVE_GENERATED_NUMBERING_CONFLICT')
        return body
    return text


def render_numbering_role(source_text, generated, role):
    wanted = _validated_role(role)
    pattern = {'main': MAIN, 'sub': SUB, 'circled': CIRCLED, 'project': PROJECT}[wanted[0]]
    if role['role']=='composite' and CHINESE_MAIN.fullmatch(role['source_prefix']): pattern=CHINESE_MAIN
    match = pattern.match(source_text)
    if match is None or match[1] != role['source_prefix'] or identity(match[1]) != wanted:
        raise ValueError('NATIVE_NUMBERING_SOURCE_CHANGED')
    return role['source_prefix'] + check_generated_numbering(generated, role)
