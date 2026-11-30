"""Prove a range parent is represented by its exact shared-material instruction.

This does not waive leaf or source coverage. Synthetic range containers have no
separate printed heading; the one material instruction must cover their exact
consecutive children and refer to that same range in source text.
"""
import re
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import parts
from services.reference_layout.native_selectors import flatten_selectors

RANGE = re.compile(r'(\d+)\s*[-–—～~至]\s*(\d+)\Z')


def covered_range_parents(source, structure, bindings, roles):
    _, paragraphs = source_tree(source)
    role_map = {row['selector']: row['role'] for row in roles or []}
    groups = {row['id']: set(row['question_ids']) for row in structure.get('material_groups', [])}
    proofs = set()
    for section in structure['sections']:
        for parent in section['questions']:
            match = RANGE.fullmatch(str(parent.get('number_label', '')))
            children = parent.get('children') or []
            if not match or not children or any(c.get('children') for c in children): continue
            first, last = int(match[1]), int(match[2])
            if first >= last or [str(c.get('number_label')) for c in children] != [str(i) for i in range(first,last+1)]: continue
            group = parent.get('material_group_id')
            if groups.get(group) not in ({parent['id']}, {c['id'] for c in children}): continue
            expected = re.compile(r'完成\s*'+str(first)+r'\s*[-–—～~至]\s*'+str(last)+r'\s*题[。．.\s]*\Z')
            for entry in bindings:
                paragraph = paragraphs.get(entry['paragraph_id'])
                if paragraph is None or entry.get('action') != 'replace': continue
                source_parts = parts(paragraph)
                for index, selectors in enumerate(entry['selectors']):
                    atoms = flatten_selectors([selectors])
                    if (index < len(source_parts) and len(atoms) == 1
                            and atoms[0].split('/')[0] == group and role_map.get(atoms[0]) == 'reading_instruction'
                            and expected.search(''.join(node.text or '' for node in source_parts[index]))):
                        proofs.add(parent['id'])
    from services.reference_layout.native_numbering_roles import compile_numbering_role
    questions = {}
    def visit(q):
        questions[q['id']] = q
        for child in q.get('children', []): visit(child)
    for section in structure['sections']:
        for q in section['questions']: visit(q)
    for parent in questions.values():
        group = parent.get('material_group_id')
        def leaves(node):
            return set().union(*(leaves(c) for c in node['children'])) if node.get('children') else {node['id']}
        if not parent.get('children') or groups.get(group) not in ({parent['id']},leaves(parent),leaves(parent)|{parent['id']}): continue
        for entry in bindings:
            paragraph = paragraphs.get(entry['paragraph_id'])
            if paragraph is None or entry.get('action') != 'replace': continue
            source_parts = parts(paragraph)
            for index, selectors in enumerate(entry['selectors']):
                atoms = flatten_selectors([selectors])
                role = next((r for r in roles or [] if len(atoms)==1 and r['selector']==atoms[0]), {})
                if (index < len(source_parts) and len(atoms)==1 and atoms[0].split('/')[0]==group
                        and role.get('label_owner_id')==parent['id'] and role.get('role') in {'passage','material_title','reading_instruction'}
                        and compile_numbering_role(''.join(n.text or '' for n in source_parts[index]),parent['id'],questions)):
                    proofs.add(parent['id'])
    return proofs
