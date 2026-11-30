"""Native OOXML source analysis; public briefs contain no original question text."""
import hashlib
import re
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as ET

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
NS = {'w': W, 'r': R, 'a': A}
SUPPORTED_SOURCE = 'd3e3244fac7e176dd271c5ed00c840d4d7121a1cd293a6758f6cd3dc8298c5e6'


def q(name):
    return '{' + W + '}' + name


def own_nodes(paragraph, expression):
    """Nested textbox paragraphs own their content; ancestors never count it twice."""
    return [node for node in paragraph.xpath(expression, namespaces=NS)
            if next((p for p in node.iterancestors() if p.tag == q('p')), None) is paragraph]


def text(node):
    nodes = own_nodes(node, './/w:t') if node.tag == q('p') else node.xpath('.//w:t', namespaces=NS)
    return ''.join(item.text or '' for item in nodes)


def own_inline_nodes(paragraph):
    from .native_tab_runs import tab_runs
    tab_runs(paragraph)  # Validation only; splitting is confined to output filling.
    return own_nodes(paragraph, './/w:t|.//w:r/w:tab|.//a:blip')


def part_boundary_images(paragraph):
    result, index = {}, 0
    for node in own_inline_nodes(paragraph):
        if node.tag == '{'+A+'}blip':
            result[index] = [node.get('{'+R+'}embed')];index += 1
        elif node.tag == q('tab'): index += 1
    return result


def parts(paragraph):
    """Own leaf content in document order; textboxes never duplicate descendant text."""
    groups = [[]]
    nodes = own_inline_nodes(paragraph)
    for node in nodes:
        if node.tag == q('t'): groups[-1].append(node)
        else: groups.append([])
    if not nodes and paragraph.xpath('.//w:txbxContent', namespaces=NS): return []
    return groups


def paragraphs(block, index):
    if block.tag == q('p'):
        yield f'b{index:03}', block
    elif block.tag == q('tbl'):
        for row_index, row in enumerate(block.findall('w:tr', NS)):
            for cell_index, cell in enumerate(row.findall('w:tc', NS)):
                for p_index, paragraph in enumerate(cell.findall('w:p', NS)):
                    yield f'b{index:03}.r{row_index:02}.c{cell_index:02}.p{p_index:02}', paragraph


def analyze(source):
    raw = Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SUPPORTED_SOURCE:
        raise ValueError('SAMPLE_SPECIFIC_UNSUPPORTED_SOURCE: this compiler only supports the authorized grade-3 source')
    with ZipFile(source) as archive:
        document = ET.fromstring(archive.read('word/document.xml'))
    body = document.find('w:body', NS)
    boundaries = [i for i, block in enumerate(body)
                  if block.tag == q('p') and re.fullmatch(r'\s*答案(?:解析|与解析|参考)?[：:]?\s*', text(block))]
    if len(boundaries) != 1:
        raise ValueError('Expected exactly one explicit teacher-answer boundary')
    boundary = boundaries[0]
    sections = body[boundary-1].xpath('./w:pPr/w:sectPr', namespaces=NS)
    if len(sections) != 1:
        raise ValueError('Student section geometry must end immediately before answer heading')
    slots = []
    question = None
    for index, block in enumerate(body[:boundary-1]):
        match = re.match(r'^(\d+)[．.、]', text(block))
        if match:
            question = int(match.group(1))
        for identifier, paragraph in paragraphs(block, index):
            groups = parts(paragraph)
            original = [''.join(n.text or '' for n in group) for group in groups]
            if not any(value.strip() for value in original):
                continue
            fixed = all(not re.search(r'[\u4e00-\u9fffA-Za-z]', value) for value in original)
            lengths = [len(value) for value in original]
            slots.append({'id': identifier, 'block': index, 'question': question,
                'fixed_response_rule': fixed, 'lengths': lengths,
                'sha256': hashlib.sha256('\n'.join(original).encode()).hexdigest()})
    images = body[:boundary-1]
    student_image_ids = []
    for block in images:
        student_image_ids.extend(block.xpath('.//a:blip/@r:embed', namespaces=NS))
    questions = {slot['question'] for slot in slots if slot['question'] is not None}
    if questions != set(range(1, 21)) or len(student_image_ids) != 6 or len(slots) != 129:
        raise ValueError('Supported source structure invariants changed')
    return {'sample_specific': True, 'source_sha256': hashlib.sha256(raw).hexdigest(), 'boundary': boundary,
            'slots': slots, 'student_image_ids': student_image_ids}, document
