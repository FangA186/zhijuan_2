"""Editable option columns for standard drafts or repeated source-layout evidence.

Prefers the source/template column evidence, but a group stays horizontal only while every
option fits one line in its cell. Overflow, formulas and option images drop the group to one
option per line; the table keeps bookmarks and the full option text at its native size.
"""
from math import ceil

from docx.shared import Pt

from .docx_helpers import children
from .node_bookmarks import add_bookmark
from .render_claims import claim_node


def _has_nested_children(content, options):
    """Options carrying child images or blocks cannot share a squeezed option cell."""
    return any(children(content, option['node_id']) for option in options)


def _preferred(document, options, columns):
    if columns == 'adaptive':
        from .adaptive_options import adaptive_preferred
        return adaptive_preferred(document, options)
    if columns is None:
        return len(options)
    return int(columns)


def _label_and_body(option):
    number = option.get('number_label') or ''
    text = option['text']
    if number and not any(text.lstrip().startswith(number + mark)
                          for mark in ('.', '．', '、', ')', '）')):
        return number + '. ', text
    return '', text


def _option_columns_mode(document, formatting):
    layout = formatting.get('option_layout')
    if layout == 'vertical':
        return False, None
    if layout == 'horizontal':
        return True, None
    if getattr(document, '_reference_adaptive_options', False):
        return True, 'adaptive'
    if getattr(document, '_reference_option_columns', None):
        return True, document._reference_option_columns
    if getattr(document, '_draft_compact', False):
        return True, None
    return False, None


def render_option_group(document, content, options, *, columns=None):
    """Render one contiguous run of leaf option nodes in an aligned option table."""
    if not options or any(n['kind'] != 'option' for n in options):
        return False
    if _has_nested_children(content, options):
        return False
    from .adaptive_options import fit_columns
    columns = fit_columns(document, options, _preferred(document, options, columns))
    if columns <= 1:
        # Single-column options render cleanly as normal paragraphs rather than a bordered 1-col table.
        return False
    table = document.add_table(rows=ceil(len(options) / columns), cols=columns)
    profile = getattr(document, '_reference_option_style', None)
    for index, option in enumerate(options):
        p = table.cell(index // columns, index % columns).paragraphs[0]
        add_bookmark(p._p, option['node_id'])
        claim_node(document, option['node_id'], 'choice_layout')
        label, body = _label_and_body(option)
        if label:
            p.add_run(label)
        p.add_run(body)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = index // columns < (len(options) - 1) // columns
        if profile:
            from .source_typography import set_run_style
            for run in p.runs:
                set_run_style(run, profile)
    return True


def render_options(document, content, node, *, columns=None):
    """Render all children when every child of node is a leaf option."""
    options = children(content, node['node_id'])
    if not options or any(n['kind'] != 'option' for n in options):
        return False
    return render_option_group(document, content, options, columns=columns)


def render_question_children(document, content, node, formatting, render_child):
    """Render children in exact sibling order, grouping contiguous leaf option runs."""
    kids = children(content, node['node_id'])
    enabled, columns = _option_columns_mode(document, formatting)
    if not enabled:
        for child in kids:
            render_child(child)
        return
    run = []

    def flush():
        if not run:
            return
        if not render_option_group(document, content, run, columns=columns):
            for opt in run:
                render_child(opt)
        run.clear()

    for child in kids:
        if child['kind'] == 'option':
            run.append(child)
        else:
            flush()
            render_child(child)
    flush()
