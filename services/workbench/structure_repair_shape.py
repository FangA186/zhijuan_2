"""Construct the real public shape and require complete semantic atom coverage."""
import jsonschema
from services.reference_layout.native_selectors import flatten_selectors
from .native_requirements import content_requirements
from services.exam.student_generation_skeleton import apply_shape
from services.reference_layout.native_public import public_atoms


def _legacy_shape_diagnostics(record):
    slots = record['question_slots']
    requirements = content_requirements(record['manifest'], {owner: owner for owner in slots},
        record.get('asset_semantics'))
    expected = {selector for entry in record['manifest']['entries']
        for selector in flatten_selectors(entry['selectors']) + list(entry['images'].values())
        if not selector.startswith('context/')}
    actual, failures = set(), []
    for owner, fields in requirements.items():
        if not fields: continue  # Parent/group identities without mapped components are not emitted here.
        kind = 'multiple_choice' if any(item['component_path'].startswith('option/') for item in fields) else 'short_answer'
        public = {'local_id': owner, 'kind': kind, 'prompt': [], 'options': [],
            'children': [], 'score_x100': 100, 'material_ids': [], 'answer_space_lines': 0}
        try:
            apply_shape(public, {'native_content_requirements': fields})
            for block in public['prompt'] + [block for option in public['options'] for block in option['content']]:
                if block['type'] == 'diagram':
                    block.clear(); block.update(type='asset', asset_id='shape-only-no-file', alt='shape validation')
            actual.update(public_atoms([public]))
        except jsonschema.ValidationError as exc:
            failures.append(f'{owner}:{exc.validator}')
    if failures:
        raise ValueError('NATIVE_REPAIR_PUBLIC_SHAPE_INVALID:' + ','.join(failures))
    return {'missing_atoms': sorted(expected - actual), 'extra_atoms': sorted(actual - expected)}


def shape_diagnostics(record):
    if not record.get('semantic_profile'):
        return _legacy_shape_diagnostics(record)
    from services.reference_layout.native_semantics_projection import semantic_projection
    slots=record['question_slots']
    projected=semantic_projection(record['manifest'],slots)
    expected=set(projected.values())
    requirements=content_requirements(record['manifest'],slots,record.get('asset_semantics'),
                                      semantic_profile=record['semantic_profile'])
    actual,failures=set(),[]
    for index,(target,fields) in enumerate(requirements.items()):
        if not fields: continue
        local=f'shape_probe_{index}'  # Frozen target IDs can contain colon/UUID syntax.
        kind='multiple_choice' if any(x['component_path'].startswith('option/') for x in fields) else 'short_answer'
        public={'local_id':local,'kind':kind,'prompt':[],'options':[],
                'children':[],'score_x100':100,'material_ids':[],'answer_space_lines':0}
        try:
            apply_shape(public,{'native_content_requirements':fields})
            for block in public['prompt']+[b for option in public['options'] for b in option['content']]:
                if block['type']=='diagram':
                    block.clear();block.update(type='asset',asset_id='shape-only-no-file',alt='shape validation')
            atoms=public_atoms([public])
            actual.update((target,atom.split('/',1)[1]) for atom in atoms)
        except jsonschema.ValidationError as exc:
            failures.append(f'{target}:{exc.validator}')
    if failures:
        raise ValueError('NATIVE_REPAIR_PUBLIC_SHAPE_INVALID:'+','.join(failures))
    # Diagnostics are in the actual target namespace, never a fabricated source owner.
    display=lambda pairs:sorted(f'{target}/{path}' for target,path in pairs)
    return {'missing_atoms':display(expected-actual),'extra_atoms':display(actual-expected)}


def validate_shape_closure(record):
    diagnostics = shape_diagnostics(record)
    if diagnostics['missing_atoms'] or diagnostics['extra_atoms']:
        raise ValueError('NATIVE_REPAIR_PUBLIC_SHAPE_NOT_CLOSED')


def shape_repair_owners(bindings):
    """Index gaps and sparse tables can only be repaired within the same owner."""
    groups = {}
    for entry in bindings:
        for selector in flatten_selectors(entry['selectors']) + list(entry['images'].values()):
            if selector.startswith('context/'): continue
            owner, suffix = selector.split('/', 1)
            path = suffix.split('/')
            offset = 1 if path[0] == 'prompt' else 2
            block = int(path[offset])
            prefix = '/'.join(path[:offset])
            groups.setdefault((owner, prefix), {}).setdefault(block, []).append(path[offset + 1:])
    result = set()
    for (owner, _), blocks in groups.items():
        if set(blocks) != set(range(max(blocks) + 1)): result.add(owner)
        for tails in blocks.values():
            if not any(tails): continue
            headers = {int(tail[1]) for tail in tails if tail and tail[0] == 'header'}
            cells = {(int(tail[1]), int(tail[2])) for tail in tails if tail and tail[0] == 'cell'}
            width = max(headers | {col for _, col in cells}, default=-1) + 1
            height = max((row for row, _ in cells), default=-1) + 1
            if (not height or headers != set(range(width))
                    or cells != {(row, col) for row in range(height) for col in range(width)}):
                result.add(owner)
    return sorted(result)
