"""Same-source student paper and answer-sheet DOCX rendering."""
from .docx_helpers import (add_image, as_bytes, bookmarked_paragraph, children, new_document,
                           roots, score_labels)
from .render_claims import assert_claims_complete, attach_claims, claim_node, is_claimed


def _node_text(node, labels):
    from .score_placement import strip_duplicate_number
    text = node['text']
    label = labels.get(node['node_id'], '')
    if node['kind'] == 'question':
        num = node['number_label']
        prefix = f"第{num}题 " if num else ''
        return prefix + label + strip_duplicate_number(text, num, 'question')
    if node['kind'] == 'subquestion':
        num = node['number_label']
        prefix = f"{num} " if num else ''
        return prefix + label + strip_duplicate_number(text, num, 'subquestion')
    if node['kind'] == 'option' and node.get('number_label'):
        number = node['number_label']
        prefix = '' if any(text.lstrip().startswith(number + mark) for mark in ('.', '．', '、', ')', '）')) else number + '. '
        return prefix + text
    if node['kind'] == 'section' and node.get('number_label'):
        if not text.lstrip().startswith(node['number_label']):
            text = node['number_label'] + '、' + text
    if label:
        return (text + ' ' + label) if text else label
    return text


def _render_node(document, content, node, assets, store, labels, answer_space_renderer=None):
    from .formatting import effective_format
    formatting = effective_format(content, node)
    from .letter_layout import render_letter
    if render_letter(document, content, node, labels, answer_space_renderer):
        return
    from .composite_render import render_composite
    if (getattr(document, '_draft_compact', False) or getattr(document, '_draft_composite', False)) and formatting.get('option_layout') != 'vertical' and render_composite(document, content, node, labels):
        return
    kind = node['kind']
    from .reading_layout import add_reading_label
    add_reading_label(document, content, node)
    if kind == 'section':
        paragraph = bookmarked_paragraph(document, node, _node_text(node, labels), bold=True)
        paragraph.paragraph_format.keep_with_next = True
        claim_node(document, node['node_id'], 'render_student.section')
    elif kind in {'question', 'subquestion'}:
        text = _node_text(node, labels)
        number = node.get('number_label')
        style = formatting.get('question_number_style', 'plain' if getattr(document, '_draft_english', False) else 'chinese')
        if kind == 'question' and number:
            from .formatting import question_number
            suffix = getattr(document, '_reference_number_suffix', None)
            prefix = (str(number) + suffix if suffix and 'question_number_style' not in formatting
                      else question_number(number, style)) + ' '
            text = text.replace(f'第{number}题 ', prefix, 1)
        if getattr(document, '_inplace_ascii_numbering', False):
            from .score_placement import assemble_inplace_text
            text = assemble_inplace_text(number, kind, node['text'],
                                         labels.get(node['node_id'], ''),
                                         getattr(document, '_score_positions', {}).get(node['node_id']))
        bold = (not getattr(document, '_draft_compact', False)
                and not getattr(document, '_inherit_template_styles', False))
        paragraph = bookmarked_paragraph(document, node, text, bold=bold)
        # Only keep a stem glued to its own direct children (options/answer lines/first subquestion);
        # never chain sibling subquestions into an unbreakable multi-question block.
        paragraph.paragraph_format.keep_with_next = bool(children(content, node['node_id']))
        # Keep a short multi-part stem together; long passages may paginate.
        paragraph.paragraph_format.keep_together = len(text) <= 1200 and text.count('\n') < 12
        claim_node(document, node['node_id'], f'render_student.{kind}')
        from .choice_layout import render_question_children
        render_question_children(
            document, content, node, formatting,
            lambda child: _render_node(document, content, child, assets, store, labels, answer_space_renderer),
        )
        return
    elif kind == 'image':
        add_image(document, node, assets, store)
        claim_node(document, node['node_id'], 'render_student.image')
    elif kind == 'answer_space' and answer_space_renderer and answer_space_renderer(document, node):
        if not is_claimed(document, node['node_id']):
            claim_node(document, node['node_id'], 'render_student.answer_renderer')
    elif kind == 'answer_space':
        from .answer_lines import render_long_answer
        from .blank_answer_space import render_blank_answer_space
        if render_long_answer(document, node) is None and not render_blank_answer_space(document, node):
            paragraph = bookmarked_paragraph(document, node, node['text'] or '作答区')
            paragraph.paragraph_format.keep_together = len(node['text'].splitlines()) <= 4
        claim_node(document, node['node_id'], 'render_student.answer_space')
    else:
        paragraph = bookmarked_paragraph(document, node, _node_text(node, labels))
        claim_node(document, node['node_id'], f'render_student.{kind}')
        if kind == 'option':
            options = [n for n in children(content, node['parent_id']) if n['kind'] == 'option']
            paragraph.paragraph_format.keep_with_next = bool(options and options[-1]['node_id'] != node['node_id'])
    for child in children(content, node['node_id']):
        _render_node(document, content, child, assets, store, labels, answer_space_renderer)


def student_docx(content, spec, scoring, assets, store, *, confirmed, show_scores=False):
    from .paper_delivery import PAPER_ANSWER_NOTICE, PAPER_ONLY, delivery_mode, has_separate_answer_sheet
    paper_only = delivery_mode(spec) == PAPER_ONLY
    status = '客户确认版本' if confirmed else '标准排版初稿／待客户确认'
    if content['status'] == 'PARTIAL':
        status += '／未完整'
    document = new_document(spec, content['title'], status)
    document._draft_compact = True
    document._draft_on_paper = not has_separate_answer_sheet(spec)
    scan_form = (spec.get('layout_preferences', {}).get('layout_profile') or {}).get('scan_form')
    if paper_only:
        document.add_paragraph(PAPER_ANSWER_NOTICE)

    labels = score_labels(scoring) if confirmed or show_scores else {}
    if (confirmed or show_scores) and scoring and scoring.get('status') != 'NOT_APPLICABLE':
        from .scoring import calculate_scores
        total = calculate_scores(scoring)['maximum_x100']
        if total is not None:
            document.add_paragraph(f'满分：{total / 100:g}分')
    if scan_form:
        from .pdf_exam_body import render_exam_nodes
        render_exam_nodes(document,content,labels,assets,store)
    else:
        attach_claims(document, content)
        for root in roots(content):
            _render_node(document, content, root, assets, store, labels)
        assert_claims_complete(document)
    from .node_bookmarks import assert_node_coverage
    assert_node_coverage(document, content)
    from .formatting import apply_document_format
    apply_document_format(document, content)
    data = as_bytes(document)
    from .docx_helpers import assert_docx
    if scan_form:
        from .pdf_exam_spreads import paginate_exam
        data = paginate_exam(data,spec,content['title'])
    assert_docx(data)
    return data


def _answer_block(document, content, node, labels, bold=True):
    from .letter_layout import render_letter
    if render_letter(document, content, node, labels):
        return
    paragraph = bookmarked_paragraph(document, node, _node_text(node, labels), bold=bold)
    paragraph.paragraph_format.keep_with_next = True
    options = [n for n in children(content, node['node_id']) if n['kind'] == 'option']
    spaces = [n for n in children(content, node['node_id']) if n['kind'] == 'answer_space']
    if options:
        document.add_paragraph('选项：' + '；'.join(_node_text(n, {}) for n in options)).paragraph_format.keep_with_next = True
    if spaces:
        for space in spaces:
            if space['text'].strip():
                paragraph = bookmarked_paragraph(document, space, space['text'])
                paragraph.paragraph_format.keep_together = len(space['text'].splitlines()) <= 4
            else:
                for _ in range(4):
                    document.add_paragraph('____________________________________________________________')
    elif options:
        document.add_paragraph('作答：________________')
    else:
        for _ in range(4):
            document.add_paragraph('____________________________________________________________')


def answer_sheet_docx(content, spec, scoring, assets, store, *, confirmed):
    document = new_document(spec, content['title'] + '答题卡',
                            '客户确认版本' if confirmed else '无分值预览／待客户确认')
    labels = score_labels(scoring) if confirmed else {}
    by_id = {node['node_id']: node for node in content['nodes']}
    from .answer_tree import answer_nodes, assert_answer_coverage
    for node, needs_answer in answer_nodes(content):
        if needs_answer:
            profile = (spec.get('layout_preferences') or {}).get('typography')
            _answer_block(document, content, node, labels, profile['body']['bold'] if profile else True)
        else:
            profile = (spec.get('layout_preferences') or {}).get('typography')
            paragraph = bookmarked_paragraph(document, node, _node_text(node, labels), bold=profile['body']['bold'] if profile else True)
            paragraph.paragraph_format.keep_with_next = True
    assert_answer_coverage(document, content)
    for item in ((scoring or {}).get('items', []) if confirmed else []):
        if item['kind'] != 'independent':
            continue
        names = [by_id[owner]['text'] for owner in item['owner_node_ids'] if owner in by_id and by_id[owner]['text']]
        points = f"{item['points_x100'] / 100:g}分" if item['points_x100'] is not None else '未定'
        document.add_paragraph('独立评分栏：' + ('、'.join(names) or '、'.join(item['owner_node_ids'])) + f"（{points}）")
    from .formatting import apply_document_format
    apply_document_format(document, content)
    data = as_bytes(document)
    from .docx_helpers import assert_docx
    assert_docx(data)
    return data
