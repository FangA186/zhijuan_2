"""Replace content within original runs while retaining paragraph/run geometry."""
import copy
import re

from lxml import etree as ET

from .native_model import NS, parts, q


def unpack_markers(value):
    clean, spans, cursor = [], [], 0
    for match in re.finditer(r'【([^【】]+)】', value):
        clean.append(value[cursor:match.start()])
        start = sum(map(len, clean))
        clean.append(match.group(1))
        spans.append((start, start+len(match.group(1))))
        cursor = match.end()
    clean.append(value[cursor:])
    text = ''.join(clean)
    if '【' in text or '】' in text:
        raise ValueError('Unbalanced emphasis marker')
    return text, spans


def paragraph_properties(groups):
    candidates = [node for group in groups for node in group if (node.text or '').strip()]
    meaningful = [node for node in candidates if re.search(r'[\w\u4e00-\u9fff]',node.text or '')]
    candidates = meaningful or candidates
    totals, samples = {}, {}
    bold = []
    for node in candidates:
        properties = node.getparent().find('w:rPr',NS)
        properties = copy.deepcopy(properties) if properties is not None else ET.Element(q('rPr'))
        weight=properties.find('w:b',NS)
        value=weight.get(q('val'),'true') if weight is not None else None
        if value is not None and value not in {'true','1','on','false','0','off'}:
            raise ValueError('NATIVE_FONT_WEIGHT_INVALID')
        bold.append(value in {'true','1','on'} if value is not None else None)
        for child in list(properties):
            if ET.QName(child).localname in {'b','bCs','i','iCs','u','em','highlight','shd'}:
                properties.remove(child)
        key = ET.tostring(properties,method='c14n')
        totals[key] = totals.get(key,0)+len(re.sub(r'\s','',node.text or ''))
        samples[key] = properties
    result = copy.deepcopy(samples[max(totals,key=totals.get)]) if totals else ET.Element(q('rPr'))
    if bold and all(value is True for value in bold):
        ET.SubElement(result,q('b'))
    elif bold and all(value is False for value in bold):
        ET.SubElement(result,q('b'),{q('val'):'0'})
    return result


def append_text(run,value):
    for index,line in enumerate(value.split('\n')):
        if index:
            ET.SubElement(run,q('br'))
        ET.SubElement(run,q('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=line


def fill_paragraph(paragraph, replacements, *, literal_prefixes=None):
    from .native_tab_runs import split_tab_runs
    split_tab_runs(paragraph)
    groups = parts(paragraph)
    if len(groups) != len(replacements):
        raise ValueError('Inline figure/text segment count changed')
    # Source run boundaries encode old words/spaces. Use a stable paragraph base,
    # never redistribute new words into source spacer-font or old semantic runs.
    base = paragraph_properties(groups)
    prefixes = [''] * len(groups) if literal_prefixes is None else literal_prefixes
    if not isinstance(prefixes, list) or len(prefixes) != len(groups):
        raise ValueError('Trusted literal prefix count changed')
    for nodes, value, prefix in zip(groups,replacements,prefixes,strict=True):
        if not isinstance(prefix, str): raise ValueError('Invalid trusted structural prefix')
        if prefix:
            from .native_printed_labels import identity
            if not isinstance(prefix, str) or identity(prefix) is None or not value.startswith(prefix):
                raise ValueError('Invalid trusted structural prefix')
        clean, spans = unpack_markers(value[len(prefix):])
        clean = prefix + clean
        spans = [(left+len(prefix),right+len(prefix)) for left,right in spans]
        if not nodes:
            if clean:
                raise ValueError('Cannot add text to an originally empty inline region')
            continue
        parent = nodes[0].getparent().getparent()
        position = parent.index(nodes[0].getparent())
        for node in nodes:
            run = node.getparent()
            if run.getparent() is not parent or any(child.tag not in {q('rPr'),q('t')} for child in run):
                raise ValueError('Unsupported text run; refusing lossy replacement')
            if len(run.findall('w:t',NS)) != 1:
                raise ValueError('Unsupported multi-text run')
            parent.remove(run)
        boundaries = sorted({0,len(clean),*(bound for span in spans for bound in span)})
        for left,right in zip(boundaries,boundaries[1:]):
            if left==right:
                continue
            properties = copy.deepcopy(base)
            if any(start<=left and finish>=right for start,finish in spans):
                ET.SubElement(properties,q('em'),{q('val'):'dot'})
                weight=properties.find('w:b',NS)
                if weight is None:
                    ET.SubElement(properties,q('b'))
                else:weight.set(q('val'),'1')
            from .native_symbol_runs import append_shaped_runs
            position = append_shaped_runs(parent,position,properties,clean[left:right],append_text)


def clean_revision_markup(root):
    for element in list(root.iter()):
        local = ET.QName(element).localname
        if local in {'del', 'moveFrom', 'commentRangeStart', 'commentRangeEnd', 'commentReference',
                     'delText', 'delInstrText', 'proofErr', 'bookmarkStart', 'bookmarkEnd'}:
            if element.getparent() is not None:
                element.getparent().remove(element)
        elif local in {'ins', 'moveTo'} and element.getparent() is not None:
            parent, position = element.getparent(), element.getparent().index(element)
            for child in list(element):
                parent.insert(position, child)
                position += 1
            parent.remove(element)
        elif local.endswith('PrChange') or local in {'trackRevisions', 'rsids'}:
            if element.getparent() is not None:
                element.getparent().remove(element)
        for key in list(element.attrib):
            if ET.QName(key).localname.startswith('rsid'):
                del element.attrib[key]


_SAFE_EQ_RE = re.compile(r'^\s*eq\s+\\', re.IGNORECASE)
_UNSAFE_FIELD_RE = re.compile(
    r'https?://|file:|\\\\|\b(?:includetext|includepicture|dde|ddeauto|hyperlink|link|import|macrobutton|docproperty|docvariable|ref|pageref|styleref|autonum|seq|mergefield)\b',
    re.IGNORECASE,
)


def _is_safe_eq_instr(instr):
    text = (instr or '').strip()
    return bool(_SAFE_EQ_RE.match(text) and not _UNSAFE_FIELD_RE.search(text))


def reject_unsafe_fields(root):
    """Reject any field code except balanced static Word EQ typography fields."""
    for simple in root.xpath('.//w:fldSimple', namespaces=NS):
        if not _is_safe_eq_instr(simple.get(q('instr'))):
            raise ValueError('Unknown field code could restore old/external content')
    stack = []
    for node in root.xpath('.//w:fldChar|.//w:instrText', namespaces=NS):
        local = ET.QName(node).localname
        if local == 'fldChar':
            kind = node.get(q('fldCharType'))
            if kind == 'begin':
                stack.append({'parts': [], 'in_instr': True})
            elif kind == 'separate':
                if not stack:
                    raise ValueError('Unknown field code could restore old/external content')
                stack[-1]['in_instr'] = False
            elif kind == 'end':
                if not stack or not _is_safe_eq_instr(''.join(stack.pop()['parts'])):
                    raise ValueError('Unknown field code could restore old/external content')
            else:
                raise ValueError('Unknown field code could restore old/external content')
        elif local == 'instrText':
            if not stack or not stack[-1]['in_instr']:
                raise ValueError('Unknown field code could restore old/external content')
            stack[-1]['parts'].append(node.text or '')
    if stack:
        raise ValueError('Unknown field code could restore old/external content')


def footer_fields(root, *, centered=False):
    """Replace stale source formula/cached page numbers with live standard fields."""
    original = root.find('w:p', NS)
    properties = original.find('w:pPr', NS) if original is not None else None
    for child in list(root):
        root.remove(child)
    paragraph = ET.SubElement(root, q('p'))
    if properties is not None:
        paragraph.append(copy.deepcopy(properties))
    properties = paragraph.find('w:pPr', NS)
    missing_properties = properties is None
    if properties is None:
        properties = ET.SubElement(paragraph, q('pPr'))
    if centered or missing_properties:
        for child in list(properties):
            if child.tag in {q('jc'), q('ind'), q('tabs')}:
                properties.remove(child)
        ET.SubElement(properties, q('jc'), {q('val'): 'center'})
        ET.SubElement(properties, q('ind'), {q('left'): '0', q('right'): '0', q('firstLine'): '0'})
    for value, field in [('第', None), ('1', 'PAGE'), ('页 共', None), ('1', 'NUMPAGES'), ('页', None)]:
        container = ET.SubElement(paragraph, q('fldSimple'), {q('instr'): field}) if field else paragraph
        ET.SubElement(ET.SubElement(container, q('r')), q('t')).text = value
