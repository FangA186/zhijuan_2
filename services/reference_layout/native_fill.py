"""Fill the specifically supported grade-3 source; no production service hooks."""
import copy
import hashlib
import json
import re
from pathlib import Path

import jsonschema
from lxml import etree as ET

from .native_assets import generate
from .native_contract import build_contract
from .native_model import NS, analyze, paragraphs, parts, q, text
from .native_package import sanitized, write_package
from .native_text import clean_revision_markup, fill_paragraph, reject_unsafe_fields


def build_student(source, content, output):
    model, document = analyze(source)
    schema, _ = build_contract(model)
    jsonschema.Draft202012Validator(schema).validate(content)
    body = document.find('w:body', NS)
    student_section = copy.deepcopy(body[model['boundary']-1].find('w:pPr/w:sectPr', NS))
    for child in list(body)[model['boundary']-1:]:
        body.remove(child)
    body.append(student_section)
    # Geometry comes from the original STUDENT section, never the answer section.
    numbering = student_section.find('w:pgNumType', NS)
    if numbering is None:
        numbering = ET.SubElement(student_section,q('pgNumType'))
    numbering.set(q('start'),'1')
    lookup = {slot['id']: slot for slot in model['slots']}
    changed, fixed_blanks = [], []
    for index, block in enumerate(body):
        for identifier, paragraph in paragraphs(block,index):
            if identifier not in lookup:
                continue
            slot = lookup[identifier]
            if slot['fixed_response_rule']:
                if '★' in text(paragraph):
                    fill_paragraph(paragraph,['□'])
                    fixed_blanks.append(identifier)
                continue
            values = content['slots'][identifier]
            old = [''.join(n.text or '' for n in group) for group in parts(paragraph)]
            # Generic section/instruction labels may repeat; substantive source prose may not.
            if sum(map(len,old)) >= 18 and values == old:
                raise ValueError(f'Original substantive content was retained: {identifier}')
            fill_paragraph(paragraph,values)
            changed.append(identifier)
    # Fixed source row heights clipped new legitimate text: keep their minimum,
    # but allow the existing tables to grow rather than shrink student font sizes.
    expanded_rows = 0
    for height in document.xpath('//w:trHeight[@w:hRule="exact"]',namespaces=NS):
        height.set(q('hRule'),'atLeast')
        expanded_rows += 1
    for prompt in [body[45],body[84]]:
        properties = prompt.find('w:pPr',NS)
        if properties is None:
            properties = ET.Element(q('pPr'))
            prompt.insert(0,properties)
        keep = properties.find('w:keepNext',NS)
        if keep is None:
            keep = ET.SubElement(properties,q('keepNext'))
        keep.set(q('val'),'1')
    compact_row = body[85].find('w:tr',NS)
    row_properties = compact_row.find('w:trPr',NS)
    if row_properties is None:
        row_properties = ET.Element(q('trPr'))
        compact_row.insert(0,row_properties)
    if row_properties.find('w:cantSplit',NS) is None:
        ET.SubElement(row_properties,q('cantSplit'))
    for row in body[64].findall('w:tr',NS)[:2]:
        properties = row.find('w:trPr',NS)
        if properties is None:
            properties = ET.Element(q('trPr'))
            row.insert(0,properties)
        header = properties.find('w:tblHeader',NS)
        if header is None:
            header = ET.SubElement(properties,q('tblHeader'))
        header.set(q('val'),'1')
    # The source trailing empty paragraph can force a completely blank final page.
    # It carries no content or section geometry; remove only this empty tail.
    removed_empty_tail = 0
    while len(body)>1 and body[-2].tag == q('p') and not text(body[-2]).strip():
        if body[-2].xpath('.//w:drawing|.//w:pict|.//w:br|.//w:sectPr',namespaces=NS):
            break
        body.remove(body[-2])
        removed_empty_tail += 1
    clean_revision_markup(document)
    reject_unsafe_fields(document)
    forbidden = document.xpath('//w:altChunk|//w:object|//w:footnoteReference|//w:endnoteReference',namespaces=NS)
    if forbidden:
        raise ValueError('Unsupported embedded/private document content')
    if any('答案解析' in text(block) for block in body):
        raise ValueError('Answer section marker reached student body')
    for index,node in enumerate(document.xpath('//*[local-name()="docPr" or local-name()="cNvPr"]')):
        node.set('name',f'new-student-figure-{index+1}')
        node.set('descr','新内容图，内部文字为栅格；正文可编辑')
    package, images = sanitized(source,document,generate(content['assets']))
    target = Path(output)
    target.parent.mkdir(parents=True,exist_ok=True)
    write_package(package,target)
    report = {'sample_specific': True, 'production_or_blind_solve_pass': False,
        'source_sha256': model['source_sha256'], 'student': str(target),
        'replaced_content_slots': changed, 'old_star_ratings_cleared': fixed_blanks,
        'q20_stem_and_single_cell_table_kept_together': True,
        'material_three_repeat_header_rows': 2,
        'fixed_rows_allowed_to_expand': expanded_rows,
        'source_body_field_codes': 0, 'removed_empty_tail_paragraphs': removed_empty_tail,
        'new_figures': {name:hashlib.sha256(raw).hexdigest() for name,raw in images.items()},
        'student_package_parts': sorted(package), 'original_answer_section_removed': True,
        'original_answer_media_retained': False, 'raster_image_text_editable': False,
        'layout_acceptance': 'PENDING_INDEPENDENT_REVIEW'}
    target.with_suffix('.build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report


def build_teacher(content,target):
    from docx import Document
    document = Document()
    document.add_heading('教师答案｜本地开发验证，非正式验收卷',0)
    for number in range(1,21):
        document.add_paragraph(f'{number}．{content["teacher_answers"][str(number)]}')
    document.save(target)
