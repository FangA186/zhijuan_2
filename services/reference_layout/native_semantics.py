"""Versioned, answer-free source component roles and trusted physical capacities."""
import re
from .native_manifest import source_tree, digest
from .native_model import NS, q, parts
from .native_selectors import flatten_selectors
from .native_circled_selectors import source_circled_layout

from .native_semantic_roles import ROLES, MATERIAL_ROLES, TABLE_ROLES, owner_roles
RESPONSE_MARKS = re.compile(r'[\s_＿—─━﹏…⋯.．·（）()\[\]【】□☐①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]+\Z')


def question_slots_v2(structure):
    from services.workbench.native_template_workflow import question_slots
    from services.workbench.template_binding import _leaves
    result = question_slots(structure)
    groups = {}
    for section in structure['sections']:
        for question in section['questions']:
            leaves = list(_leaves(question))
            for leaf, group in leaves:
                if group:
                    from services.workbench.template_binding import project_structure
                    projected, _ = project_structure(structure)
                    sec = next(s for s in projected['sections'] if s['section_id'] == section['id'])
                    target = next(s['material_group_id'] for s in sec['slots']
                                  if s['slot_id'] == result[leaf['id']])
                    if group in groups and groups[group] != target:
                        raise ValueError('NATIVE_SEMANTIC_GROUP_AMBIGUOUS')
                    groups[group] = target
            def visit(parent):
                if parent.get('children'):
                    result[parent['id']] = result[next(_leaves(parent))[0]['id']]
                    for child in parent['children']: visit(child)
            visit(question)
    declared = {item['id'] for item in structure.get('material_groups', [])}
    if declared != set(groups): raise ValueError('NATIVE_SEMANTIC_GROUPS_INCOMPLETE')
    if declared & set(result): raise ValueError('NATIVE_SEMANTIC_OWNER_COLLISION')
    return {**result, **groups}


def source_facts(source, *, version=3):
    root, paragraphs = source_tree(source)
    tables = list(root.iter(q('tbl')))
    from .native_option_tables import option_table_labels
    from .native_layout_tables import layout_table
    layout_tables = {table for table in tables if version >= 3 and layout_table(table)}
    option_labels = {node: label for table in tables for node, label in option_table_labels(table).items()}
    result = {}
    for pid, node in paragraphs.items():
        table = next(iter(node.iterancestors(q('tbl'))), None)
        coords = None
        if table is not None and table not in layout_tables:
            cell = next(node.iterancestors(q('tc')))
            row = next(node.iterancestors(q('tr')))
            cells = list(row.findall(q('tc')))
            start = sum(int((c.find('w:tcPr/w:gridSpan', NS).get(q('val'))
                        if c.find('w:tcPr/w:gridSpan', NS) is not None else '1'))
                        for c in cells[:cells.index(cell)])
            span = cell.find('w:tcPr/w:gridSpan', NS)
            coords = {'table': tables.index(table), 'row': list(table.findall(q('tr'))).index(row),
                      'column': start, 'column_span': int(span.get(q('val'))) if span is not None else 1}
        texts = [''.join(n.text or '' for n in group) for group in parts(node)]
        result[pid] = {'source_order': int(pid[5:]), 'table_coordinates': coords, 'parts': texts,
                       'source_option_label': option_labels.get(node)}
    return result


def compile_profile(source, structure, manifest, component_roles, *, version=3):
    if version not in {2,3}: raise ValueError('NATIVE_SEMANTIC_VERSION_INVALID')
    slots = question_slots_v2(structure)
    facts = source_facts(source, version=version)
    roles = {item['selector']: item for item in component_roles}
    if len(roles) != len(component_roles): raise ValueError('NATIVE_SEMANTIC_ROLE_DUPLICATE')
    expected = {s for e in manifest['entries'] for s in
                flatten_selectors(e['selectors']) + flatten_selectors(list(e['images'].values())) if not s.startswith('context/')}
    if set(roles) != expected: raise ValueError('NATIVE_SEMANTIC_ROLES_INCOMPLETE')
    groups = {g['id']: set(g['question_ids']) for g in structure.get('material_groups', [])}
    labels = {}
    questions = {}
    numbering_roles = {}
    descendants = {}
    def visit(question):
        questions[question['id']] = question
        labels[question['id']] = question.get('number_label')
        descendants[question['id']] = {q['id'] for q, _ in __import__(
            'services.workbench.template_binding', fromlist=['_leaves'])._leaves(question)}
        for child in question.get('children', []): visit(child)
    for section in structure['sections']:
        for question in section['questions']: visit(question)
    compiled = {}
    for entry in manifest['entries']:
        fact = facts[entry['paragraph_id']]
        for index, selector_set in enumerate(entry['selectors']):
            segments = source_circled_layout(fact['parts'][index], selector_set)
            from .native_inline_choices import source_inline_choices
            choices = source_inline_choices(fact['parts'][index], selector_set)
            from .native_embedded_gaps import source_gap_layout
            gaps = source_gap_layout(fact['parts'][index], selector_set)
            for atom_index, selector in enumerate(flatten_selectors([selector_set])):
                if selector.startswith('context/'): continue
                item = roles[selector]; role = item['role']; owner = selector.split('/')[0]
                if role not in ROLES or owner not in slots: raise ValueError('NATIVE_SEMANTIC_ROLE_INVALID')
                if role not in owner_roles(owner in groups):
                    raise ValueError('NATIVE_SEMANTIC_MATERIAL_OWNER_INVALID')
                owner_leaves = (set().union(*(descendants.get(q,{q}) for q in groups[owner]))
                                if owner in groups else descendants.get(owner,{owner}))
                label_owner = item.get('label_owner_id')
                if label_owner is not None and (label_owner not in labels or
                        not owner_leaves & descendants[label_owner]):
                    raise ValueError('NATIVE_SEMANTIC_LABEL_OWNER_INVALID')
                material_bank = (version >= 3 and owner in groups and role=='passage' and label_owner is None
                    and len({s.partition('/')[0] for s in selector_set})==1)
                if segments is not None and not material_bank and (role != 'question_stem' or label_owner != owner
                        or questions.get(owner, {}).get('children')):
                    raise ValueError('NATIVE_CIRCLED_LABEL_OWNER_REQUIRED')
                raw_text = (gaps or choices or segments)[atom_index]['source'] if gaps or choices or segments else fact['parts'][index]
                gap = gaps[atom_index] if gaps else None
                if gaps:
                    group = selector_set[0].split('/')[0]
                    if group not in groups: raise ValueError('NATIVE_EMBEDDED_GAP_GROUP_INVALID')
                    if gap['number'] and (owner not in groups[group] or str(labels.get(owner)) != gap['number'] or role != 'response_blank' or label_owner is not None):
                        raise ValueError('NATIVE_EMBEDDED_GAP_OWNER_INVALID')
                if choices and ((atom_index == 0 and (role != 'question_stem' or label_owner != owner))
                        or (atom_index > 0 and (role != 'option' or label_owner is not None))):
                    raise ValueError('NATIVE_INLINE_CHOICE_ROLE_INVALID')
                text = raw_text.strip()
                from .native_numbering_roles import compile_numbering_role
                if label_owner is None and role in {'question_stem', 'question_heading', 'table_cell'}:
                    relevant = [key for key in questions if descendants.get(owner, {owner}) & descendants[key]]
                    if any(compile_numbering_role(raw_text, key, questions) for key in relevant):
                        raise ValueError('NATIVE_SEMANTIC_LABEL_OWNER_REQUIRED')
                if label_owner is not None:
                    numbering = compile_numbering_role(raw_text, label_owner, questions)
                    if numbering is None: raise ValueError('NATIVE_SEMANTIC_LABEL_SOURCE_MISMATCH')
                    numbering_roles[selector] = numbering
                from .native_option_tables import validate_table_role
                validate_table_role(fact, role, selector, TABLE_ROLES)
                gap_punctuation = gap and not gap['number'] and re.fullmatch(r'[.,!?;:。！？；：…\s]+', text)
                if RESPONSE_MARKS.fullmatch(text) and role != 'response_blank' and not gap_punctuation:
                    raise ValueError('NATIVE_SEMANTIC_RESPONSE_BLANK_ROLE_REQUIRED')
                if role == 'response_blank' and not (gap and gap['number']) and (not text or not RESPONSE_MARKS.fullmatch(text)):
                    raise ValueError('NATIVE_SEMANTIC_RESPONSE_BLANK_SOURCE_INVALID')
                if role == 'rating' and not re.fullmatch(r'[★☆√×□☑☐\s]{1,12}', text):
                    raise ValueError('NATIVE_SEMANTIC_RATING_SOURCE_INVALID')
                compiled[selector] = {'role': role, 'source_order': fact['source_order'],
                    **({'embedded_gap_group':group, 'printed_gap_number':gap['number']} if gap and gap['number'] else {}),
                    'max_characters': max(4, len(text)), 'table_coordinates': fact['table_coordinates'],
                    'label_owner_id': label_owner, 'printed_label': labels.get(label_owner),
                    **({'numbering_role': numbering_roles[selector]} if selector in numbering_roles else {})}
        for selector in flatten_selectors(list(entry['images'].values())):
            if selector == 'context/student_fields' or selector.startswith('context/public_margin/'): continue
            if selector.startswith('context/'):
                raise ValueError('NATIVE_SEMANTIC_CONTEXT_ASSET_UNSUPPORTED')
            item = roles[selector]
            if item['role'] != 'diagram' or selector.split('/')[0] not in slots:
                raise ValueError('NATIVE_SEMANTIC_ASSET_ROLE_INVALID')
            compiled[selector] = {'role': item['role'], 'source_order': fact['source_order'],
                'max_characters': None, 'table_coordinates': fact['table_coordinates'],
                'label_owner_id': item.get('label_owner_id'), 'printed_label': None}
    from .native_material_order import validate_material_order
    validate_material_order(compiled, groups, questions, descendants, include_leaf_components=version>=3)
    value = {'version': version, 'component_roles': component_roles, 'components': compiled, 'numbering_roles': numbering_roles}
    return {**value, 'digest': digest(value)}
