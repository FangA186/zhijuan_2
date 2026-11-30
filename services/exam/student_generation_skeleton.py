"""Allocate public blocks from frozen native shape requirements, never source text."""
from .student_generation_input import native_requirements


def apply_shape(public, slot):
    requirements = native_requirements(slot.get('native_content_requirements', []))
    groups = {}
    for requirement in requirements:
        parts = requirement['component_path'].split('/')
        owner = 'prompt' if parts[0] == 'prompt' else parts[1]
        index = 1 if owner == 'prompt' else 2
        groups.setdefault(owner, []).append((int(parts[index]), parts[index + 1:], requirement))
    for owner, entries in groups.items():
        if owner == 'prompt':
            blocks = public['prompt']
        else:
            option = next((option for option in public['options'] if option['id'] == owner), None)
            if option is None:
                option = {'id': owner, 'content': []}
                public['options'].append(option)
            blocks = option['content']
        blocks[:] = [{'type': 'text', 'text': '请创作对应的新题公开内容'} for _ in range(max(e[0] for e in entries) + 1)]
        for index, tail, requirement in entries:
            kind = requirement['type']
            if tail:
                if blocks[index]['type'] != 'table':
                    blocks[index] = {'type': 'table', 'headers': [], 'rows': []}
                block = blocks[index]
                col = int(tail[-1])
                width = max(col + 1, len(block['headers']))
                block['headers'].extend(['新表头'] * (width - len(block['headers'])))
                if tail[0] == 'cell':
                    row = int(tail[1])
                    while len(block['rows']) <= row:
                        block['rows'].append(['新数据'] * width)
                for row in block['rows']:
                    row.extend(['新数据'] * (width - len(row)))
            elif kind == 'asset':
                from .student_native_diagrams import skeleton
                blocks[index] = skeleton(requirement)
        for block in blocks:
            if block['type'] == 'table' and not block['rows']:
                block['rows'] = [['新数据'] * len(block['headers'])]
    if groups and any(owner != 'prompt' for owner in groups):
        public['options'] = [option for option in public['options'] if option['id'] in groups]
    for child, source in zip(public.get('children', []), slot.get('child_slots', [])):
        apply_shape(child, source)
    if slot.get('shared_choice_bank'):
        from services.reference_layout.native_shared_choice_projection import validate_bank_contract
        bank=validate_bank_contract(slot['shared_choice_bank'])
        for child in public['children']:
            child['options']=[{'id':letter,'content':[{'type':'text','text':f'共享项{i+1}'}]}
                for i,letter in enumerate(bank['option_ids'])]
    return public
