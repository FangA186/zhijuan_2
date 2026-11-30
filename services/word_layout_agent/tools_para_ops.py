"""Paragraph-level OOXML mutation helpers for WordLayoutSession."""
from copy import deepcopy
import re

from docx.oxml.ns import qn

from .tools_table_ops import ensure_child, ensure_ppr, ensure_rpr, has_image, set_bool_prop

ALIGN_VALUES = {'left', 'center', 'right', 'both', 'distribute'}
_BRACKET_RE = re.compile(r'([（(])([\u3000 \t_]+)([）)])')
_RULE_LINE_RE = re.compile(r'^[\s\u3000_—－\-─━═]+$')


def apply_copy_style(src_el, targets, properties):
    props = set(properties or ('font', 'size', 'indent', 'spacing', 'alignment'))
    src_ppr = src_el.find(qn('w:pPr'))
    src_r = next((r for r in src_el.findall(qn('w:r')) if r.find(qn('w:rPr')) is not None), None)
    src_rpr = src_r.find(qn('w:rPr')) if src_r is not None else (src_ppr.find(qn('w:rPr')) if src_ppr is not None else None)
    updated = []
    for bid, _, el in targets:
        ppr = ensure_ppr(el)
        if src_ppr is not None:
            for key, tag in (('indent', 'w:ind'), ('spacing', 'w:spacing'), ('alignment', 'w:jc'), ('pStyle', 'w:pStyle')):
                if key not in props:
                    continue
                src_node = src_ppr.find(qn(tag))
                if src_node is None:
                    continue
                if tag == 'w:spacing' and has_image(el) and src_node.get(qn('w:lineRule')) == 'exact':
                    continue
                old = ppr.find(qn(tag))
                if old is not None:
                    ppr.remove(old)
                ppr.append(deepcopy(src_node))
        if src_rpr is not None and props & {'font', 'size', 'bold'}:
            for r in el.findall(qn('w:r')):
                rpr = ensure_rpr(r)
                for key, tags in (('font', ('w:rFonts',)), ('size', ('w:sz', 'w:szCs')), ('bold', ('w:b', 'w:bCs'))):
                    if key not in props:
                        continue
                    for tag in tags:
                        src_node = src_rpr.find(qn(tag))
                        old = rpr.find(qn(tag))
                        if old is not None:
                            rpr.remove(old)
                        if src_node is not None:
                            rpr.append(deepcopy(src_node))
        updated.append(bid)
    return updated, sorted(props)


def apply_paragraph_layout(targets, *, left_pt=None, first_line_pt=None, first_line_chars=None,
                           space_before_pt=None, space_after_pt=None, line_spacing=None,
                           alignment=None, font_size_pt=None, bold=None):
    if alignment is not None and alignment not in ALIGN_VALUES:
        raise ValueError(f'alignment 必须为 {sorted(ALIGN_VALUES)} 之一')
    if line_spacing is not None and not (0.9 <= float(line_spacing) <= 2.5):
        raise ValueError('line_spacing 必须在 0.9~2.5 倍行距之间')
    if font_size_pt is not None and not (7.5 <= float(font_size_pt) <= 28.0):
        raise ValueError('font_size_pt 必须在 7.5~28 pt 之间')
    updated = []
    for bid, _, el in targets:
        ppr = ensure_ppr(el)
        if any(v is not None for v in (left_pt, first_line_pt, first_line_chars)):
            ind = ensure_child(ppr, 'w:ind')
            if left_pt is not None:
                ind.set(qn('w:left'), str(max(0, int(round(float(left_pt) * 20)))))
            if first_line_pt is not None:
                ind.set(qn('w:firstLine'), str(max(0, int(round(float(first_line_pt) * 20)))))
                ind.attrib.pop(qn('w:firstLineChars'), None)
            if first_line_chars is not None:
                ind.set(qn('w:firstLineChars'), str(max(0, int(round(float(first_line_chars) * 100)))))
        if any(v is not None for v in (space_before_pt, space_after_pt, line_spacing)):
            spc = ensure_child(ppr, 'w:spacing')
            if space_before_pt is not None:
                spc.set(qn('w:before'), str(max(0, int(round(float(space_before_pt) * 20)))))
            if space_after_pt is not None:
                spc.set(qn('w:after'), str(max(0, int(round(float(space_after_pt) * 20)))))
            if line_spacing is not None:
                spc.set(qn('w:line'), str(int(round(float(line_spacing) * 240))))
                spc.set(qn('w:lineRule'), 'auto')
        if alignment is not None:
            ensure_child(ppr, 'w:jc').set(qn('w:val'), alignment)
        if font_size_pt is not None or bold is not None:
            half_pt = str(int(round(float(font_size_pt) * 2))) if font_size_pt is not None else None
            for r in el.findall(qn('w:r')):
                rpr = ensure_rpr(r)
                if half_pt is not None:
                    ensure_child(rpr, 'w:sz').set(qn('w:val'), half_pt)
                    ensure_child(rpr, 'w:szCs').set(qn('w:val'), half_pt)
                if bold is not None:
                    set_bool_prop(rpr, 'w:b', bool(bold))
                    set_bool_prop(rpr, 'w:bCs', bool(bold))
        updated.append(bid)
    return updated


def apply_flow_and_breaks(targets, *, keep_next=None, keep_lines=None,
                          page_break_before=None, remove_column_breaks=False):
    updated = []
    for bid, _, el in targets:
        ppr = ensure_ppr(el)
        if keep_next is not None:
            set_bool_prop(ppr, 'w:keepNext', bool(keep_next))
        if keep_lines is not None:
            set_bool_prop(ppr, 'w:keepLines', bool(keep_lines))
        if page_break_before is not None:
            set_bool_prop(ppr, 'w:pageBreakBefore', bool(page_break_before))
        if remove_column_breaks:
            for br in list(el.iter(qn('w:br'))):
                if br.get(qn('w:type')) == 'column':
                    br.getparent().remove(br)
        updated.append(bid)
    return updated


def apply_answer_spaces(targets, *, bracket_width_chars=None, line_height_pt=None):
    updated = []
    for bid, _, el in targets:
        touched = False
        if bracket_width_chars is not None:
            n = int(bracket_width_chars)
            if not (2 <= n <= 24):
                raise ValueError('bracket_width_chars 必须在 2~24 之间')
            fill = '\u3000' * n
            for t in el.iter(qn('w:t')):
                if t.text and _BRACKET_RE.search(t.text):
                    t.text = _BRACKET_RE.sub(lambda m: f'{m.group(1)}{fill}{m.group(3)}', t.text)
                    t.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
                    touched = True
        if line_height_pt is not None:
            pt = float(line_height_pt)
            if not (12.0 <= pt <= 48.0):
                raise ValueError('line_height_pt 必须在 12~48 pt 之间')
            plain = ''.join(t.text or '' for t in el.iter(qn('w:t')))
            if not plain.strip() or _RULE_LINE_RE.match(plain):
                spc = ensure_child(ensure_ppr(el), 'w:spacing')
                spc.set(qn('w:line'), str(int(round(pt * 20))))
                spc.set(qn('w:lineRule'), 'atLeast')
                touched = True
        if touched:
            updated.append(bid)
    return updated
