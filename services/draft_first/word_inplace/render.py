"""Apply a validated word_inplace_v1 plan to a copy of the frozen source package."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from .inventory import read_source
from .compile import InplaceUnsupported
from services.draft_first.render_claims import attach_claims, claim_node


def _dominant_rpr(paragraph):
    candidates = [(sum(len(text.text or '') for text in run.iter(qn('w:t'))), run.find(qn('w:rPr')))
                  for run in paragraph.findall(qn('w:r'))]
    candidates = [(length, style) for length, style in candidates if style is not None]
    return deepcopy(max(candidates, key=lambda item: item[0])[1]) if candidates else None


def set_paragraph_text(paragraph, value):
    """Replace visible runs while retaining paragraph geometry and run style."""
    style = _dominant_rpr(paragraph)
    for child in list(paragraph):
        if child.tag != qn('w:pPr'):
            paragraph.remove(child)
    if not value:
        return
    run = OxmlElement('w:r')
    if style is not None:
        run.append(style)
    from services.draft_first.pinyin_text import has_pinyin, set_latin_face_on_r
    if has_pinyin(value):
        set_latin_face_on_r(run)
    for index, line in enumerate(value.split('\n')):
        if index:
            run.append(OxmlElement('w:br'))
        text = OxmlElement('w:t')
        text.set(qn('xml:space'), 'preserve')
        text.text = line
        run.append(text)
    paragraph.append(run)


def _disable_numbering(paragraph):
    ppr = paragraph.find(qn('w:pPr'))
    numpr = ppr.find(qn('w:numPr')) if ppr is not None else None
    if numpr is None:
        return
    num_id = numpr.find(qn('w:numId'))
    if num_id is None:
        num_id = OxmlElement('w:numId')
        numpr.append(num_id)
    num_id.set(qn('w:val'), '0')


def _verify_source(source, document, plan):
    """Check the frozen hash and re-validate anchors against this document copy."""
    from .inventory import canon, qn as inv_qn
    if sha256(source).hexdigest() != plan['source_sha256']:
        raise ValueError('源Word已改变，原位替换计划过期')
    body = document.element.body
    blocks = {'b%d' % index: child for index, child in enumerate(body)
              if child.tag != inv_qn('sectPr')}
    paragraphs = {'p%d' % index: element for index, element in enumerate(body.iter(inv_qn('p')))}
    if set(blocks) != {block['block_id'] for block in read_source(source)['blocks']}:
        raise ValueError('源区块数量已变化')
    for block_id, digest in plan['preserve']['block_fingerprints'].items():
        if canon(blocks[block_id]) != digest:
            raise ValueError('源区块指纹已变化：' + block_id)
    return blocks, paragraphs


def _apply_metadata(document, plan, paragraphs):
    for field in plan['metadata']['fields']:
        if field['action'] == 'preserve':
            continue
        paragraph = paragraphs.get(field['paragraph_id'])
        if paragraph is None:
            raise ValueError('卷头字段锚点已失效：' + field['paragraph_id'])
        if field['field'] in {'title', 'title_suffix'}:
            from .title_text import replace_title
            replace_title(paragraph, field['value'])
        else:
            set_paragraph_text(paragraph, field.get('value') or '')


def _apply_heading(document, content, section, paragraphs):
    from services.draft_first.render_student import _node_text
    from services.draft_first.template_bookmarks import mark_node
    node = next(item for item in content['nodes'] if item['node_id'] == section['node_id'])
    paragraph = paragraphs.get(section['heading_paragraph_id'])
    if paragraph is None:
        raise ValueError('大题标题锚点已失效：' + section['node_id'])
    set_paragraph_text(paragraph, _node_text(node, {}))
    _disable_numbering(paragraph)
    mark_node(paragraph, node['node_id'])
    claim_node(document, node['node_id'], 'word_inplace.section')


def _render_question(document, content, node, assets, store, labels, rendered):
    from services.draft_first.render_student import _render_node
    before = list(document.element.body)
    _render_node(document, content, node, assets, store, labels, None)
    for element in document.element.body:
        if element not in before:
            rendered.append(element)


def render_inplace_docx(source, plan, content, spec, scoring=None, assets=None, store=None, *,
                        confirmed=False, show_scores=False):
    """Render new public questions into the original package without clearing its frame."""
    from services.draft_first.template_source_safety import normalize_source_docx
    working_copy = normalize_source_docx(source)
    document = Document(BytesIO(working_copy))
    claims = attach_claims(document, content)
    blocks, paragraphs = _verify_source(source, document, plan)
    from .safety import apply_paper_answer_notice
    apply_paper_answer_notice(blocks, plan['coverage'], spec)
    from services.draft_first.standard_typography import english_document
    document._draft_english = english_document(spec, content['title'])
    document._draft_composite = True
    document._inplace_ascii_numbering = True
    typography = plan.get('typography') or {}
    evidence = plan['option_evidence']
    if evidence.get('columns'):
        document._reference_option_columns = evidence['columns']
        document._reference_option_style = typography.get('body')
    elif evidence.get('variable_columns'):
        document._reference_adaptive_options = True
        document._reference_option_widths = tuple(evidence['variable_columns'])
        document._reference_option_style = typography.get('body')
    if evidence.get('number_suffix'):
        document._reference_number_suffix = evidence['number_suffix']
    labels = {}
    if (confirmed or show_scores) and scoring:
        from services.draft_first.docx_helpers import score_labels
        labels = score_labels(scoring)
    _apply_metadata(document, plan, paragraphs)
    for section in plan['sections']:
        _apply_heading(document, content, section, paragraphs)
    body = document.element.body
    for row in plan['coverage']:
        if row['action'] == 'remove':
            body.remove(blocks[row['block_id']])
    from services.draft_first.score_placement import detect_score_positions
    detect_score_positions(document, blocks, plan['sections'])
    for section in plan['sections']:
        for question in section['questions']:
            span = [blocks[block_id] for block_id in question['block_ids']]
            node = next(item for item in content['nodes'] if item['node_id'] == question['node_id'])
            before = len(body)
            rendered = []
            _render_question(document, content, node, assets or {}, store, labels, rendered)
            generated = rendered or [child for child in list(body)[before:]]
            if not generated:
                raise InplaceUnsupported([{'block_id': node['node_id'],
                                           'reason': '新题未生成任何可见内容'}])
            from .styles import apply_generated_styles
            apply_generated_styles(document, content, generated, question.get('styles'),
                                   question['node_id'])
            first = span[0]
            for element in generated:
                first.addprevious(element)
            for element in span:
                body.remove(element)
    claims.assert_complete()
    from services.draft_first.template_bookmarks import mark_generated
    mark_generated(document.element, content)
    from lxml import etree as ET
    root = ET.fromstring(ET.tostring(document.element))
    from .package import word_inplace_package, write_package
    from .page_fields import apply_fields
    from io import BytesIO as _BytesIO
    from zipfile import ZipFile as _ZipFile
    footer_parts = {}
    if plan['page_fields'].get('operations'):
        with _ZipFile(_BytesIO(source)) as archive:
            for name in plan['page_fields']['parts']:
                footer_parts[name] = archive.read(name)
    overrides = apply_fields(footer_parts, plan['page_fields'].get('operations') or [])
    from .image_parts import generated_image_parts
    overrides.update(generated_image_parts(document))
    package = word_inplace_package(working_copy, root, content, plan, overrides)
    buffer = BytesIO()
    write_package(package, buffer)
    from services.draft_first.template_fonts import apply_font_profile
    return apply_font_profile(buffer.getvalue())
