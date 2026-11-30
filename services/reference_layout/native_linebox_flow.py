"""Resolve paragraph inheritance before allowing linear after-spacing padding."""
from lxml import etree as ET
import unicodedata
from copy import deepcopy
from .native_model import NS, q

FALSE = {'0', 'false', 'off'}


def enabled(node):
    return node is not None and node.get(q('val'), '1').lower() not in FALSE


def style_layers(files, paragraph):
    if 'word/styles.xml' not in files: raise ValueError('NATIVE_LINEBOX_STYLES_MISSING')
    styles = ET.fromstring(files['word/styles.xml'])
    ids = {item.get(q('styleId')): item for item in styles.findall('w:style', NS)}
    defaults = styles.find('w:docDefaults/w:pPrDefault/w:pPr', NS)
    default = next((item.get(q('styleId')) for item in ids.values()
        if item.get(q('type')) == 'paragraph' and item.get(q('default')) in {'1', 'true'}), None)
    selected = paragraph.find('w:pPr/w:pStyle', NS)
    current = selected.get(q('val')) if selected is not None else default
    chain, seen = [], set()
    while current is not None:
        if current in seen or current not in ids: raise ValueError('NATIVE_LINEBOX_STYLE_CHAIN_INVALID')
        seen.add(current); style = ids[current]; chain.append(style.find('w:pPr', NS))
        parent = style.find('w:basedOn', NS); current = parent.get(q('val')) if parent is not None else None
    return [layer for layer in [defaults, *reversed(chain), paragraph.find('w:pPr', NS)] if layer is not None]


def flow_signature(files, paragraph):
    # The intrinsic zero defaults apply only after resolving the complete style chain.
    spacing = {'before': '0', 'after': '0', 'beforeAutospacing': '0', 'afterAutospacing': '0'}
    contextual = False
    for layer in style_layers(files, paragraph):
        value = layer.find('w:spacing', NS)
        if value is not None: spacing.update({key.split('}')[-1]: val for key, val in value.attrib.items()})
        flag = layer.find('w:contextualSpacing', NS)
        if flag is not None: contextual = enabled(flag)
    if (contextual or any(spacing.get(key) != '0' for key in ('before', 'after'))
            or any(spacing.get(key, '0').lower() not in FALSE for key in ('beforeAutospacing', 'afterAutospacing'))
            or any(key in spacing for key in ('beforeLines', 'afterLines'))
            or spacing.get('lineRule') != 'exact'):
        return None
    try: line = int(spacing.get('line', '0'))
    except ValueError: return None
    if line <= 0 or line > 1440: return None
    has_text = False
    for run in paragraph.findall('w:r', NS):
        text = ''.join(run.xpath('./w:t/text()', namespaces=NS))
        if not text.strip(): continue
        has_text = True
        if any(unicodedata.category(char).startswith('M') for char in text): return None
        props = run.find('w:rPr', NS)
        if props is None or props.find('w:rStyle', NS) is not None: return None
        for tag in ('position', 'spacing', 'w', 'vertAlign'):
            item = props.find('w:' + tag, NS)
            if item is not None and item.get(q('val')) != {'w': '100', 'vertAlign': 'baseline'}.get(tag, '0'):
                return None
        if props.find('w:sz', NS) is None: return None
        for tag in ('sz', 'szCs'):
            size = props.find('w:' + tag, NS)
            if size is not None:
                try: points = float(size.get(q('val'))) / 2
                except (ValueError, TypeError): return None
                if not 0 < points <= line / 20: return None
    return (line, 'bounded_font_exact_grid') if has_text else None


def column_bounds(root):
    section = root.find('w:body/w:sectPr', NS)
    if section is None: raise ValueError('NATIVE_LINEBOX_SECTION_MISSING')
    size, margins, cols = (section.find('w:' + key, NS) for key in ('pgSz', 'pgMar', 'cols'))
    if size is None or margins is None or cols is None: raise ValueError('NATIVE_LINEBOX_GEOMETRY_MISSING')
    count = int(cols.get(q('num'), '1')); width = int(size.get(q('w')))
    left, right, gutter = (int(margins.get(q(key), '0')) for key in ('left', 'right', 'gutter'))
    explicit = cols.findall('w:col', NS)
    if explicit:
        # 显式 w:col 子元素是原件真实栏几何；累计边界，总量必须与版心一致。
        if not 1 <= len(explicit) <= 4 or gutter: raise ValueError('NATIVE_LINEBOX_GEOMETRY_UNSUPPORTED')
        bounds, cursor = [], left
        for col in explicit:
            col_w = int(col.get(q('w'), '0')); col_gap = int(col.get(q('space'), '0'))
            if col_w <= 0: raise ValueError('NATIVE_LINEBOX_GEOMETRY_INVALID')
            bounds.append((float(cursor) / 20, float(cursor + col_w) / 20))
            cursor += col_w + col_gap
        # 原件常有一twip级舍入差；超过±2视为几何不一致。
        if abs((cursor - left) - (width - left - right)) > 2: raise ValueError('NATIVE_LINEBOX_GEOMETRY_INVALID')
        return bounds
    gap = int(cols.get(q('space'), '0'))
    if not 1 <= count <= 4 or gutter: raise ValueError('NATIVE_LINEBOX_GEOMETRY_UNSUPPORTED')
    body = (width - left - right - gap * (count - 1)) / count
    if body <= 0: raise ValueError('NATIVE_LINEBOX_GEOMETRY_INVALID')
    return [(float(left + index * (body + gap)) / 20, float(left + index * (body + gap) + body) / 20)
            for index in range(count)]


def document_columns(files, root):
    odd = column_bounds(root)
    settings = ET.fromstring(files['word/settings.xml']) if 'word/settings.xml' in files else None
    mirror = settings.find('w:mirrorMargins', NS) if settings is not None else None
    if not enabled(mirror): return {0: odd, 1: odd}
    copied = deepcopy(root); margin = copied.find('w:body/w:sectPr/w:pgMar', NS)
    left, right = margin.get(q('left')), margin.get(q('right'))
    margin.set(q('left'), right); margin.set(q('right'), left)
    return {0: odd, 1: column_bounds(copied)}
