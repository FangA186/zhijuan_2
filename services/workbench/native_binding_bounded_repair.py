"""Source-derived empty-tail repair scope; validates AI output without repairing it."""
from copy import deepcopy
import hashlib
import re
from .native_binding_diagnostics import binding_diagnostics
from services.reference_layout.native_manifest import digest, source_tree
from services.reference_layout.native_model import parts

VALIDATOR = 'native-empty-part-repair.v1'
CODES = {'NATIVE_EMPTY_SOURCE_PART_HAS_PUBLIC_ATOM',
         'NATIVE_SEMANTIC_RESPONSE_BLANK_SOURCE_INVALID'}
SCALAR = re.compile(r'([^/]+)/(prompt|option/[A-Da-d])/(0|[1-9][0-9]?)\Z')


def _keyed(rows, key):
    result = {}
    for row in rows:
        identity = row[key]
        if identity in result:
            raise ValueError('NATIVE_BOUNDED_REPAIR_DUPLICATE')
        result[identity] = row
    return result


def _canonical(value):
    value = deepcopy(value)
    bindings = _keyed(value['bindings'], 'paragraph_id')
    for row in bindings.values():
        row['images'] = _keyed(row['images'], 'relationship_id')
    value['bindings'] = bindings
    value['component_roles'] = _keyed(value['component_roles'], 'selector')
    if 'asset_semantics' in value:
        value['asset_semantics'] = _keyed(value['asset_semantics'], 'selector')
    return value


def _atoms(candidate):
    atoms = []
    for binding in candidate['bindings']:
        for value in binding['selectors']:
            atoms.extend(value if isinstance(value, list) else [value])
        atoms.extend(image['selector'] for image in binding['images'])
    return [value for value in atoms if isinstance(value, str)]


def derive_empty_part_scope(source, structure, previous):
    """Return None unless every current failure has a proven empty-tail remedy."""
    try:
        canonical = _canonical(previous)
        diagnostics = binding_diagnostics(source, structure, previous, limit=100)
        failures = diagnostics['failures']
        if not failures or diagnostics['truncated'] or any(row['code'] not in CODES for row in failures):
            return None
        source_hash = hashlib.sha256(source).hexdigest()
        if previous['source_sha256'] != source_hash:
            return None
        _, paragraphs = source_tree(source)
        positions = {(row['paragraph_id'], row['part_index']) for row in failures}
        atoms = _atoms(previous)
        allowed = []
        for pid, index in sorted(positions):
            binding = canonical['bindings'][pid]
            source_parts = parts(paragraphs[pid])
            if (binding['action'] != 'replace' or type(index) is not int
                    or index < 0 or index >= len(source_parts)
                    or any(node.text not in (None, '') for node in source_parts[index])
                    or len(binding['selectors']) != len(source_parts)):
                return None
            selector = binding['selectors'][index]
            match = SCALAR.fullmatch(selector) if isinstance(selector, str) else None
            role = canonical['component_roles'].get(selector)
            if not match or match[1] == 'context' or not role or role['role'] != 'response_blank':
                return None
            if atoms.count(selector) != 1:
                return None
            prefix = selector.rsplit('/', 1)[0] + '/'
            siblings = [atom for atom in atoms if atom.startswith(prefix)]
            if any(not SCALAR.fullmatch(atom) for atom in siblings):
                return None
            indices = [int(atom.rsplit('/', 1)[1]) for atom in siblings]
            last = int(match[3])
            if len(indices) != len(set(indices)) or sorted(indices) != list(range(last + 1)):
                return None
            allowed.append({'paragraph_id': pid, 'part_index': index, 'removed_selector': selector})
        # Multiple removals in one block must together leave a dense prefix.
        removed = {row['removed_selector'] for row in allowed}
        for row in allowed:
            prefix = row['removed_selector'].rsplit('/', 1)[0] + '/'
            remaining = sorted(int(atom.rsplit('/', 1)[1]) for atom in atoms
                               if atom.startswith(prefix) and atom not in removed)
            if remaining != list(range(len(remaining))):
                return None
        scope = {'schema_version': 1, 'validator': VALIDATOR, 'source_sha256': source_hash,
                 'structure_digest': digest(structure), 'previous_digest': digest(previous),
                 'allowed_parts': allowed}
        return {**scope, 'scope_digest': digest(scope)}
    except (ValueError, KeyError, TypeError, IndexError):
        return None


def validate_scoped_repair(new, previous, scope):
    """Reject every change except mandated null parts and matching role removals.

    Caller must rederive scope from its frozen source/structure before invoking.
    Neither proposal is mutated or returned as a corrected proposal.
    """
    try:
        unsigned = {key: value for key, value in scope.items() if key != 'scope_digest'}
        if (scope['validator'] != VALIDATOR or scope['schema_version'] != 1
                or scope['scope_digest'] != digest(unsigned)
                or scope['previous_digest'] != digest(previous)
                or scope['source_sha256'] != previous['source_sha256'] or not scope['allowed_parts']):
            raise ValueError('scope')
        expected = _canonical(previous)
        seen = set()
        for row in scope['allowed_parts']:
            pid, index, selector = row['paragraph_id'], row['part_index'], row['removed_selector']
            if (pid, index) in seen or type(index) is not int or index < 0:
                raise ValueError('scope')
            seen.add((pid, index))
            binding = expected['bindings'][pid]
            if binding['selectors'][index] != selector:
                raise ValueError('scope')
            binding['selectors'][index] = None
            if expected['component_roles'].pop(selector)['role'] != 'response_blank':
                raise ValueError('scope')
        if _canonical(new) != expected:
            raise ValueError('difference')
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise ValueError('NATIVE_BOUNDED_REPAIR_SCOPE_VIOLATION') from exc
