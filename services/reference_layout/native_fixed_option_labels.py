"""Retain only source-proven labels immediately before their option image."""
import re
from .native_model import parts, part_boundary_images
from .native_selectors import OPTION, flatten_selectors

FIXED = re.compile(r'\A([ \u00a0\u3000]*([A-Da-d])[．.、][ \u00a0\u3000]*)\Z')


def source_fixed_option_candidates(paragraph):
    boundaries = part_boundary_images(paragraph)
    result = []
    for index, group in enumerate(parts(paragraph)):
        match = FIXED.fullmatch(''.join(n.text or '' for n in group))
        images = boundaries.get(index, [])
        if match and len(images) == 1:
            result.append({'part_index': index, 'source_prefix': match[1],
                           'option_id': match[2], 'image_relationship_id': images[0]})
    return result


def fixed_option_labels(paragraph, selectors, images, structure):
    candidates = source_fixed_option_candidates(paragraph)
    candidate_indexes = {c['part_index'] for c in candidates}
    if images:
        for index, group in enumerate(parts(paragraph)):
            if (selectors[index] is None and index not in candidate_indexes
                    and FIXED.fullmatch(''.join(n.text or '' for n in group))):
                raise ValueError('NATIVE_FIXED_OPTION_IMAGE_NOT_ADJACENT')
    if not candidates: return {}
    questions = {}
    def visit(question):
        questions[question['id']] = question
        for child in question.get('children', []): visit(child)
    for section in structure.get('sections', []):
        for question in section.get('questions', []): visit(question)
    all_atoms = flatten_selectors(selectors) + flatten_selectors(list(images.values()))
    owners = {s.split('/')[0] for s in all_atoms if not s.startswith('context/')}
    result = {}
    for candidate in candidates:
        index = candidate['part_index']
        if selectors[index] is not None:
            raise ValueError('NATIVE_FIXED_OPTION_LABEL_REQUIRES_NULL')
        selector = images.get(candidate['image_relationship_id'])
        match = OPTION.fullmatch(selector) if isinstance(selector, str) else None
        if match is None or match[2] != candidate['option_id']:
            raise ValueError('NATIVE_FIXED_OPTION_IMAGE_SELECTOR_MISMATCH')
        owner = match[1]; question = questions.get(owner)
        if (owners != {owner} or question is None or question.get('children')
                or question.get('kind') not in {'single_choice','multiple_choice'}):
            raise ValueError('NATIVE_FIXED_OPTION_OWNER_INVALID')
        result[str(index)] = candidate['source_prefix']
    return result
