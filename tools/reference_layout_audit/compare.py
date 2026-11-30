"""Comparable facts and explicit review gaps, never a synthetic 90% score."""
import re


def drawing_geometry(drawings):
    keep = {'positionH', 'positionV', 'extent', 'effectExtent', 'wrapNone', 'wrapSquare',
            'wrapTight', 'wrapThrough', 'wrapTopAndBottom', 'simplePos'}
    return [{'extent': d['extent'], 'transform_extent': d['transform_extent'],
             'placement': [{'tag': p['tag'], 'attrs': p['attrs'],
                            'children': [c for c in p['children'] if c['tag'] in keep]}
                           for p in d['placement']]} for d in drawings]


def compare(source, target, source_pdf, target_pdf):
    facts = {}
    for name in ['sections', 'tables', 'style_part_sha256', 'direct_font_counts',
                 'direct_size_halfpoint_counts', 'native_ruby_count']:
        facts[name + '_equal'] = source[name] == target[name]
    facts['style_part_property_sha256_equal'] = source.get('style_part_property_sha256') == target.get('style_part_property_sha256')
    page_tags = {'pgSz', 'pgMar', 'cols', 'docGrid'}
    facts['section_page_geometry_equal'] = [[c for c in s['children'] if c['tag'] in page_tags] for s in source['sections']] == [
        [c for c in s['children'] if c['tag'] in page_tags] for s in target['sections']]
    source_p, target_p = source['paragraphs'], target['paragraphs']
    facts['paragraph_counts'] = {'source_student': len(source_p), 'target': len(target_p)}
    facts['paragraph_property_differences'] = [i for i, (a, b) in enumerate(zip(source_p, target_p))
                                               if a['properties'] != b['properties']]
    facts['run_property_differences'] = [i for i, (a, b) in enumerate(zip(source_p, target_p))
                                         if [r['properties'] for r in a['runs']] != [r['properties'] for r in b['runs']]]
    facts['text_length_changes'] = [{'paragraph': i, 'source': a['text_length'], 'target': b['text_length']}
                                    for i, (a, b) in enumerate(zip(source_p, target_p))
                                    if a['text_length'] != b['text_length']]
    facts['drawing_counts'] = {'source_student': len(source['drawings']), 'target': len(target['drawings'])}
    facts['drawing_geometry_equal'] = drawing_geometry(source['drawings']) == drawing_geometry(target['drawings'])
    student_hashes = {h for d in source['drawings'] for h in d['media_sha256']}
    answer_hashes = set(source['package_media_sha256'].values()) - student_hashes
    target_hashes = set(target['package_media_sha256'].values())
    facts['old_student_image_hashes_in_target_package'] = sorted(student_hashes & target_hashes)
    facts['old_answer_image_hashes_in_target_package'] = sorted(answer_hashes & target_hashes)
    facts['target_media_package_count'] = len(target['package_media_sha256'])
    hard_candidates = []
    if facts['old_answer_image_hashes_in_target_package']:
        hard_candidates.append('Original answer image bytes remain in target package.')
    if target['answer_marker_hits']:
        hard_candidates.append('Answer-section markers detected in target body; inspect context.')
    if any(target['revision_counts'].values()) or target['comment_parts']:
        hard_candidates.append('Revision/comment remnants exist; inspect private-content leakage.')
    if any(target.get('whole_package_revision_counts', {}).values()):
        hard_candidates.append('Revision remnants exist in a DOCX XML part.')
    if target.get('whole_package_answer_marker_parts'):
        hard_candidates.append('Answer-section marker exists in a DOCX XML part; inspect context.')
    if any(d.get('unresolved_media_targets') for d in target['drawings']):
        hard_candidates.append('A referenced drawing media part is missing from target package.')
    facts['target_table_fixed_height_risks'] = target.get('table_fixed_height_risks', [])
    if any(c['risk'] == 'FONT_HEIGHT_EXCEEDS_AVAILABLE' for t in target.get('table_fixed_height_risks', [])
           for row in t for c in row['cells']):
        hard_candidates.append('Exact table row height minus explicit padding is below direct font/line height.')
    if source_pdf and target_pdf:
        facts['pdf_page_counts'] = {'source_student': source_pdf['measured_pages'], 'target': target_pdf['whole_pdf_pages']}
        facts['pdf_page_sizes_equal'] = [(p['width_pt'], p['height_pt']) for p in source_pdf['pages']] == [
            (p['width_pt'], p['height_pt']) for p in target_pdf['pages']]
        image_deltas, font_deltas = [], []
        for before, after in zip(source_pdf['pages'], target_pdf['pages']):
            for index, (a, b) in enumerate(zip(before.get('images', []), after.get('images', []))):
                image_deltas.append({'page': before.get('page'), 'image_order_index': index,
                                     'source_bbox': a['bbox'], 'target_bbox': b['bbox'],
                                     'delta_pt': [v-u for u, v in zip(a['bbox'], b['bbox'])]})
            def families(page):
                return {re.sub(r'^/[A-Z]{6}\+', '', f['base_font']) for f in page.get('fonts', [])}
            font_deltas.append({'page': before.get('page'), 'added': sorted(families(after)-families(before)),
                                'removed': sorted(families(before)-families(after))})
        facts['ordered_pdf_image_bbox_deltas'] = image_deltas
        facts['pdf_font_family_deltas'] = font_deltas
        if any(p['glyphs_outside_page'] for p in target_pdf['pages']):
            hard_candidates.append('PDF glyph boxes cross physical page boundary.')
        if any(p['whole_page_image_candidates'] for p in target_pdf['pages']):
            hard_candidates.append('Large image covers >80% page area; inspect background/fake editability.')
        facts['target_blank_body_pages'] = [p.get('page') for p in target_pdf['pages'] if p.get('blank_body_candidate')]
        if facts['target_blank_body_pages']:
            hard_candidates.append('PDF body has fewer than 8 glyphs and no image after excluding margins/sidebar/footer.')
    checklist = [
        ('page_structure', 20, 'Paper, orientation, margins, sections, actual PDF page count/size'),
        ('columns_reading_order', 15, 'Native columns plus human visual reading order'),
        ('question_hierarchy', 15, 'Question/section grouping and semantic completeness'),
        ('tables_answer_space', 20, 'Table grid/borders/row rules plus visible answer-space capacity'),
        ('graphics_pinyin', 20, 'Six new student image assets, location, visual pinyin/diagram correctness'),
        ('font_pagination', 10, 'Direct/inherited fonts plus PDF glyph/line/page visual review'),
    ]
    return {'facts': facts, 'hard_failure_candidates': hard_candidates,
            'rubric': [{'dimension': name, 'weight': weight, 'status': 'REVIEW', 'scope': scope,
                        'score': None} for name, weight, scope in checklist],
            'overall': 'REVIEW', 'score': None,
            'limits': ['Equal XML properties/text counts cannot independently certify layout.',
                       'No hard candidates does not prove no missing questions/answers/overlap/clipping.',
                       'Final >=90% judgment and visual review belong to the designated human/model reviewer.']}
