"""Source-owner selector grammar and source-proven numbered-label hints."""
import re
from services.reference_layout.native_printed_labels import MAIN, SUB


def selector_contract(payload):
    targets = payload.get('source_owner_ids', list(payload.get('owner_targets', {})))
    numbered, forced = [], []
    from services.reference_layout.native_semantics import RESPONSE_MARKS
    for paragraph in payload.get('native_source', {}).get('paragraphs', []):
        if paragraph.get('frozen_action') in {'exclude', 'blank', 'unmapped'}: continue
        for index, part in enumerate(paragraph.get('private_inline_text', [])):
            text = part if isinstance(part, str) else part.get('text', '')
            identity = {'paragraph_id': paragraph['paragraph_id'], 'part_index': index}
            if text and RESPONSE_MARKS.fullmatch(text):
                forced.append({**identity, 'role': 'response_blank', 'label_owner_id': None})
                continue
            if paragraph.get('table_coordinates') and re.fullmatch(r'[★☆√×□☑☐\s]{1,12}', text):
                forced.append({**identity, 'role': 'rating', 'label_owner_id': None})
                continue
            circled = re.findall(r'[①②③④⑤⑥⑦⑧⑨⑩]', text)
            if circled and text.lstrip().startswith(circled[0]):
                numbered.append({**identity, 'source_circled_labels': circled,
                    'require_explicit_label_owner': True})
                continue
            number = MAIN.match(text) or SUB.match(text)
            if number is None:
                forced.append({**identity, 'label_owner_id': None})
                continue
            numbered.append({'paragraph_id': paragraph['paragraph_id'], 'part_index': index,
                'source_prefix': number[1], 'require_explicit_label_owner': True})
        for rid in paragraph.get('image_relationship_ids', []):
            forced.append({'paragraph_id': paragraph['paragraph_id'], 'relationship_id': rid,
                           'role': 'diagram', 'label_owner_id': None})
    labels = []
    def visit(question):
        labels.append({'source_owner_id': question['id'], 'number_label': question.get('number_label'),
                       'title': question.get('title')})
        for child in question.get('children', []): visit(child)
    for section in payload.get('structure', {}).get('sections', []):
        for question in section.get('questions', []): visit(question)
    examples = []
    for owner in list(targets)[:8]:
        examples.append({'selector': owner + '/prompt/0', 'role': 'passage' if owner.startswith('mg') else 'question_stem',
                         'label_owner_id': None})
    return {'source_owner_ids': list(targets), 'source_forced_roles': forced,
        'grammar': 'OWNER/prompt/N or OWNER/option/OPTION_ID/N, optionally followed by /header/N or /cell/ROW/COLUMN. N, ROW and COLUMN are zero-based integers. Preserve existing context/... selectors exactly. Diagram image selectors also use prompt/N, not diagram/N.',
        'rules': ['OWNER must be an exact source_owner_ids member. Never use generated slot or material IDs as selector owners.',
            'Use prompt/N for all public text atoms, including passages, reading instructions, table cells and labels.',
            'Semantic role goes only in component_roles.role. Never use passage/0, reading_instruction/0, table_cell/0 or another semantic role as a selector path.',
            'A source part containing multiple consecutive circled question labels can use an array of scalar OWNER/prompt/N selectors, one per circle in source order. Each owner must be the exact frozen question whose number_label equals that circle; never use option paths for separate short-answer questions.',
            'For numbered source text, provide its actual source question ID as label_owner_id and the matching question_heading, question_stem or table_cell role, according to source evidence. Do not default numbered labels to null.',
            'Preserve source actions, atom counts, image IDs/shapes and every outside-scope binding. Do not rewrite any source or question text.'],
        'source_numbered_parts': numbered, 'label_owner_candidates': labels, 'syntax_examples': examples}


def sanitize_owner_input(payload):
    owners = list(payload.pop('owner_targets', {}))
    payload['source_owner_ids'] = owners
    payload['material_owner_ids'] = [item['id'] for item in payload.get('structure', {}).get('material_groups', [])]
    parents = []
    def visit(question):
        if question.get('children'): parents.append(question['id'])
        for child in question.get('children', []): visit(child)
    for section in payload.get('structure', {}).get('sections', []):
        for question in section.get('questions', []): visit(question)
    payload['composite_parent_ids'] = parents
    return payload
