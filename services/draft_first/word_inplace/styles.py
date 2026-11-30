"""Per-question role style prototypes from the source range, applied to new content."""
import re
from copy import deepcopy
from lxml import etree as ET
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from .inventory import own_text

QUESTION = re.compile(r'^\s*\d{1,2}\s*[．.、]')
SUBQUESTION = re.compile(r'^\s*(?:[（(]\s*\d+\s*[)）]|①|②|③)')
OPTION = re.compile(r'^\s*[A-H][．.、)）]')
PPR_ALLOWED = ('pStyle', 'keepNext', 'keepLines', 'pageBreakBefore', 'widowControl', 'ind',
               'tabs', 'jc', 'spacing', 'textAlignment')
RPR_ALLOWED = ('rFonts', 'b', 'bCs', 'i', 'iCs', 'caps', 'smallCaps', 'strike', 'dstrike',
               'color', 'spacing', 'w', 'kern', 'position', 'sz', 'szCs', 'highlight', 'u',
               'vertAlign', 'lang', 'eastAsia')
RPR_ORDER = ('rStyle', 'rFonts', 'b', 'bCs', 'i', 'iCs', 'caps', 'smallCaps', 'strike',
             'dstrike', 'outline', 'shadow', 'emboss', 'imprint', 'noProof', 'snapToGrid',
             'vanish', 'webHidden', 'color', 'spacing', 'w', 'kern', 'position', 'sz',
             'szCs', 'highlight', 'u', 'effect', 'bdr', 'shd', 'fitText', 'vertAlign',
             'rtl', 'cs', 'em', 'lang', 'eastAsianLayout', 'specVanish', 'oMath')


def _local(tag):
    return tag.rsplit('}', 1)[-1]


def _proto(paragraph):
    ppr = paragraph.find(qn('w:pPr'))
    rpr = None
    for run in paragraph.findall(qn('w:r')):
        if run.find(qn('w:rPr')) is not None:
            candidate = run.find(qn('w:rPr'))
            length = sum(len(text.text or '') for text in run.iter(qn('w:t')))
            if rpr is None or length > rpr[0]:
                rpr = (length, candidate)
    result = {'pPr': None, 'rPr': None}
    if ppr is not None:
        clean = ET.Element(qn('w:pPr'))
        for child in ppr:
            if _local(child.tag) in PPR_ALLOWED:
                clean.append(deepcopy(child))
        if len(clean):
            result['pPr'] = ET.tostring(clean, encoding='unicode')
    if rpr is not None:
        clean = ET.Element(qn('w:rPr'))
        for child in rpr[1]:
            if _local(child.tag) in RPR_ALLOWED:
                clean.append(deepcopy(child))
        if len(clean):
            result['rPr'] = ET.tostring(clean, encoding='unicode')
    return result


def _paragraphs(index, block_ids):
    elements = index['elements']['blocks']
    for block_id in block_ids:
        element = elements[block_id]
        if element.tag == qn('w:p'):
            yield element
        else:
            for paragraph in element.iter(qn('w:p')):
                yield paragraph


def extract_styles(index, block_ids):
    """Role prototypes for one source question: stem/option/subquestion/answer/image."""
    return extract_styles_from_paragraphs(list(_paragraphs(index, block_ids)))


def extract_styles_from_paragraphs(paragraphs):
    styles = {}
    texted = []
    for paragraph in paragraphs:
        tags = {_local(node.tag) for node in paragraph.iter()}
        text = own_text(paragraph).strip()
        if tags & {'drawing', 'imagedata', 'blip', 'object'}:
            styles.setdefault('image', _proto(paragraph))
            continue
        if not text:
            styles.setdefault('answer', _proto(paragraph))
            continue
        if OPTION.match(text) or ('\t' in text and re.search(r'[A-H][．.、)]', text)):
            styles.setdefault('option', _proto(paragraph))
        elif SUBQUESTION.match(text) and texted:
            styles.setdefault('subquestion', _proto(paragraph))
        elif QUESTION.match(text) or not texted:
            styles.setdefault('stem', _proto(paragraph))
        else:
            styles.setdefault('continuation', _proto(paragraph))
        texted.append(text)
    return styles


def _merge_ppr(paragraph, prototype):
    if not prototype:
        return
    source = ET.fromstring(prototype)
    ppr = paragraph.find(qn('w:pPr'))
    if ppr is None:
        ppr = OxmlElement('w:pPr')
        paragraph.insert(0, ppr)
    existing = {_local(child.tag) for child in ppr}
    for child in source:
        if _local(child.tag) not in existing:
            ppr.append(deepcopy(child))


def _ordered(rpr, incoming):
    existing = {_local(child.tag): child for child in rpr}
    for child in incoming:
        if _local(child.tag) not in existing:
            rpr.append(deepcopy(child))
    children = list(rpr)
    order = {name: position for position, name in enumerate(RPR_ORDER)}
    children.sort(key=lambda item: order.get(_local(item.tag), len(RPR_ORDER)))
    for child in children:
        rpr.remove(child)
        rpr.append(child)


def _merge_rpr(paragraph, prototype):
    if not prototype:
        return
    incoming = ET.fromstring(prototype)
    for run in paragraph.findall(qn('w:r')):
        rpr = run.find(qn('w:rPr'))
        if rpr is None:
            rpr = OxmlElement('w:rPr')
            run.insert(0, rpr)
        _ordered(rpr, incoming)


def apply_generated_styles(document, content, generated, styles_by_question, question_id):
    """Merge source role styles, then let the current explicit content format win."""
    from services.draft_first.docx_helpers import node_bookmark
    from services.draft_first.formatting import effective_format, paragraph_format
    reverse = {node_bookmark(node['node_id']): node for node in content['nodes']}
    styles = styles_by_question or {}
    for element in generated:
        for paragraph in element.iter(qn('w:p')):
            node = None
            for start in paragraph.findall(qn('w:bookmarkStart')):
                node = reverse.get(start.get(qn('w:name')))
                if node is not None:
                    break
            role = {'question': 'stem', 'option': 'option', 'subquestion': 'subquestion',
                    'answer_space': 'answer', 'image': 'image'}.get(
                        node['kind'] if node else 'question')
            if node is None:
                role = 'subquestion' if element.tag == qn('w:tbl') else None
            if role in {'answer', None}:
                continue
            prototype = styles.get(role) or (styles.get('stem') if role == 'subquestion' else None)
            if prototype:
                _merge_ppr(paragraph, prototype.get('pPr'))
                _merge_rpr(paragraph, prototype.get('rPr'))
            if node is not None:
                values = effective_format(content, node)
                if values:
                    paragraph_format(Paragraph(paragraph, document), values)
