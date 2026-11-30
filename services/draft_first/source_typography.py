"""Freeze typography from classified source paragraphs, without copying prose."""
from collections import Counter
from copy import deepcopy
from lxml import etree as ET
import json
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.shared import Pt

DEFAULT = {'family': '宋体', 'size_pt': 12.0, 'bold': False}


def family(value):
    # A converter may emit an ordered alias list, e.g. 宋体;SimSun.
    # Keep its first declared face, including unfamiliar/custom fonts.
    return str(value or '宋体').split(';')[0].strip()


def paragraph_style(element, document, fallback=None):
    fallback = fallback or DEFAULT
    paragraph = Paragraph(element, document)
    choices = Counter()
    for run in paragraph.runs:
        weight = len(run.text.strip().replace('_', ''))
        if not weight:
            continue
        resolved = {}
        defaults = document.styles.element.find(qn('w:docDefaults'))
        default_run = defaults.find(qn('w:rPrDefault')) if defaults is not None else None
        chain = []
        style = paragraph.style
        while style is not None:
            chain.append(style.element)
            style = style.base_style
        chain += [run._r]
        for element in [default_run, *reversed(chain[:-1]), chain[-1]]:
            if element is None:
                continue
            prop = element.find(qn('w:rPr'))
            if prop is not None:
                for child in prop:
                    resolved[child.tag] = deepcopy(child)
        fonts = resolved.get(qn('w:rFonts'))
        faces = {key: family(value) for key, value in (fonts.attrib.items() if fonts is not None else [])
                 if key in {qn('w:'+k) for k in ('ascii','hAnsi','eastAsia','cs')}}
        name = faces.get(qn('w:eastAsia')) or faces.get(qn('w:ascii')) or paragraph.style.font.name
        props = ET.Element(qn('w:rPr'))
        for tag, child in resolved.items():
            if tag not in {qn('w:'+k) for k in ('vanish','webHidden','specVanish','rStyle')}:
                props.append(child)
        size = run.font.size or paragraph.style.font.size
        bold = run.bold if run.bold is not None else paragraph.style.font.bold
        choices[(family(name), size.pt if size else fallback['size_pt'], bool(bold),
                 json.dumps(faces, sort_keys=True), ET.tostring(props).decode())] += weight
    if not choices:
        return dict(fallback)
    font, size, bold, fonts, props = choices.most_common(1)[0][0]
    return {'family': font, 'size_pt': size, 'bold': bold, 'fonts': json.loads(fonts), 'rPr': props}


def source_typography(source, proposal):
    from .template_source_safety import open_source_docx
    return document_typography(open_source_docx(source), proposal)


def document_typography(document, proposal):
    from .template_inventory import source_elements
    blocks, paragraphs = source_elements(document)
    bodies = [paragraph_style(blocks[s['body_style_block_id']], document) for s in proposal['sections']]
    ordinary = [s for s in bodies if s['family'] in {'宋体', 'SimSun', 'NSimSun'}] or bodies
    selected = Counter((s['family'],s['size_pt'],s['bold']) for s in ordinary).most_common(1)[0][0]
    body = next(dict(s) for s in ordinary if (s['family'], s['size_pt'], s['bold']) == selected)
    title = {'family':'宋体','size_pt':18.0,'bold':True}
    metadata = {'family':'宋体','size_pt':10.0,'bold':False}
    for block in proposal['source_blocks']:
        for field in block.get('fields', []):
            if field['field'] == 'title':
                title = paragraph_style(paragraphs[field['paragraph_id']], document, title)
            elif field['field'] == 'duration':
                metadata = paragraph_style(paragraphs[field['paragraph_id']], document, metadata)
    material = next((dict(s) for s in bodies if s['family'] in {'楷体', 'KaiTi', '楷体_GB2312'}), dict(body))
    return {'title':title,'body':body,'material':material,'metadata':metadata,
            'heading':{**body,'bold':True},'footer':{**body,'size_pt':10.0,'bold':False}}


def set_run_style(run, style):
    if style.get('rPr'):
        existing = run._r.find(qn('w:rPr'))
        if existing is not None:
            run._r.remove(existing)
        from docx.oxml import parse_xml
        run._r.insert(0, parse_xml(style['rPr']))
    fonts = run._r.get_or_add_rPr().get_or_add_rFonts()
    declared = style.get('fonts') or {qn('w:'+s):style['family'] for s in ('ascii','hAnsi','eastAsia','cs')}
    for key, value in declared.items():
        fonts.set(key, value)
    from .pinyin_text import has_pinyin, LATIN_FACE
    if has_pinyin(run.text):
        fonts.set(qn('w:ascii'), LATIN_FACE)
        fonts.set(qn('w:hAnsi'), LATIN_FACE)
    run.font.size = Pt(style['size_pt'])
    run.bold = style['bold']


def style_document(document, profile):
    for name, role in [('Normal','body'),('Title','title'),('Heading 1','heading'),('Heading 2','heading'),('Footer','footer')]:
        if name not in document.styles:
            continue
        style = document.styles[name]
        values = profile[role]
        style.font.name = values['family']; style.font.size = Pt(values['size_pt']); style.font.bold = values['bold']
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        # Source converters sometimes declare a CJK face only as ascii/hAnsi.
        # Fresh documents need that same face explicit for their CJK slot.
        fonts.set(qn('w:eastAsia'), values['family'])
        # Fresh companion styles must not retain python-docx's unrelated theme.
        for key in list(fonts.attrib):
            if key.endswith('Theme') or key.endswith('theme'):
                del fonts.attrib[key]
        for key, value in (values.get('fonts') or {qn('w:'+s):values['family'] for s in ('ascii','hAnsi','eastAsia','cs')}).items():
            fonts.set(key, value)
