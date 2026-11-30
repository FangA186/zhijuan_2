"""Compact passage-bound choices/blanks without rewriting stored question text."""
import re
from docx.shared import Pt, Inches
from .docx_helpers import children, bookmarked_paragraph
from .node_bookmarks import add_bookmark
from .render_claims import claim_node


def _plain(text):
    return re.sub(r'[\W_\d]+', '', text, flags=re.UNICODE).casefold()


def render_composite(document, content, node, labels):
    if node['kind'] != 'shared_material':
        return False
    questions = children(content, node['node_id'])
    if not questions or any(q['kind'] != 'question' for q in questions):
        return False
    by_id = {n['node_id']: n for n in content['nodes']}
    ancestor = by_id.get(node['parent_id'], {})
    title = ancestor.get('text', '').split('\n')[0]
    cloze = '完形填空' in title
    blanks = '语法填空' in title or '七选五' in title
    refs = node.get('source_refs', [])
    cloze = cloze or 'presentation:cloze' in refs
    blanks = blanks or any(r in refs for r in ('presentation:inline_blank', 'presentation:seven_choose_five'))
    if not (cloze or blanks):
        return False
    passage = _plain(node['text'])
    for q in questions:
        # Compact only when no unique stem or image would disappear.
        if _plain(q['text']) and _plain(q['text']) not in passage:
            if any(r.startswith('presentation:') for r in refs):
                raise ValueError('组合题题干与共享材料不一致，请同步修改材料：' + q['node_id'])
            return False
        for child in children(content, q['node_id']):
            if child['kind'] not in {'option', 'answer_space'} or children(content, child['node_id']):
                return False
            if child['kind'] == 'answer_space':
                if getattr(document, '_draft_on_paper', False) or re.sub(r'[\s_＿作答区：:]', '', child['text']):
                    return False
    max_options = max(sum(c['kind'] == 'option' for c in children(content, q['node_id'])) for q in questions)
    if cloze and not max_options:
        return False
    paragraph = bookmarked_paragraph(document, node, node['text'])
    claim_node(document, node['node_id'], 'composite_render')
    paragraph.paragraph_format.keep_with_next = False
    if cloze:
        table = document.add_table(rows=0, cols=max_options + 1)
        table.autofit = False
        section = document.sections[-1]
        width = section.page_width - section.left_margin - section.right_margin
        number_width = Inches(.65 if labels else .35)
        table.columns[0].width = number_width
        for index in range(1, max_options + 1):
            table.columns[index].width = int((width - number_width) / max_options)
        for q in questions:
            cells = table.add_row().cells
            p = cells[0].paragraphs[0]
            add_bookmark(p._p, q['node_id'])
            claim_node(document, q['node_id'], 'composite_render')
            from .formatting import effective_format, question_number
            formatting = effective_format(content, q)
            p.add_run(question_number(q.get('number_label'), formatting.get('question_number_style', 'plain'))
                      + labels.get(q['node_id'], ''))
            for child in children(content, q['node_id']):
                if child['kind'] == 'answer_space':
                    add_bookmark(cells[0].paragraphs[0]._p, child['node_id'])
                    claim_node(document, child['node_id'], 'composite_render')
            options = [c for c in children(content, q['node_id']) if c['kind'] == 'option']
            if formatting.get('option_layout') == 'vertical' and options:
                cell = cells[1].merge(cells[-1]) if len(cells) > 2 else cells[1]
                paragraphs = [cell.paragraphs[0]] + [cell.add_paragraph() for _ in options[1:]]
            else:
                paragraphs = [cell.paragraphs[0] for cell in cells[1:]]
            for p, option in zip(paragraphs, options):
                add_bookmark(p._p, option['node_id'])
                claim_node(document, option['node_id'], 'composite_render')
                number = option.get('number_label') or ''
                prefix = number + '. ' if number and not option['text'].lstrip().startswith(number + '.') else ''
                p.add_run(prefix + option['text'])
            for cell in cells:
                cell.paragraphs[0].paragraph_format.space_after = Pt(0)
    else:
        for q in questions:
            # The numbered blank in the passage is the editable answer location.
            add_bookmark(paragraph._p, q['node_id'])
            claim_node(document, q['node_id'], 'composite_render')
            for child in children(content, q['node_id']):
                if child['kind'] == 'option':
                    p = document.add_paragraph((child.get('number_label') or '') + '. ' + child['text'])
                    add_bookmark(p._p, child['node_id'])
                    claim_node(document, child['node_id'], 'composite_render')
                else:
                    add_bookmark(paragraph._p, child['node_id'])
                    claim_node(document, child['node_id'], 'composite_render')
    return True
