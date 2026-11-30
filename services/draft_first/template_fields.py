"""Trusted public fields and fresh numbering for cloned template frames."""
from copy import deepcopy
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.shared import Pt
from .render_student import _node_text

FIELDS = {'score_label': '得分', 'reviewer_label': '评卷人', 'student_name': '姓名：________',
          'student_class': '班级：________', 'student_number': '考号：________', 'total_label': '总分', 'blank': ''}


def field_values(spec, content, section, labels, confirmed):
    return {**FIELDS, 'title': content['title'],
            'duration': f"考试时间：{spec['duration_minutes']}分钟" + ('' if confirmed else '（无分值初稿）'),
            'section_title': _node_text(section, labels) if section else '', '_spec': spec}


def clone_frame(block, paragraph_lookup, fields, values, document, section_id=None, typography=None,
                trace_ids=False):
    clone = deepcopy(block)
    old = list(block.iter(qn('w:p')))
    new = list(clone.iter(qn('w:p')))
    mapping = {p: new[i] for i, p in enumerate(old)}
    if trace_ids:
        from .layout_header_format import SOURCE_ID
        identifiers = {id(paragraph): key for key, paragraph in paragraph_lookup.items()}
        for index, paragraph in enumerate(new):
            key = identifiers.get(id(old[index]))
            if key:
                paragraph.set(SOURCE_ID, key)
    run_styles = {}
    for p in old:
        candidates = [(sum(len(t.text or '') for t in run.iter(qn('w:t'))), run.find(qn('w:rPr')))
                      for run in p.findall(qn('w:r'))]
        candidates = [(length, style) for length, style in candidates if style is not None]
        if candidates:
            run_styles[p] = deepcopy(max(candidates, key=lambda item: item[0])[1])
    for text in clone.iter(qn('w:t')):
        text.text = ''
    for node in list(clone.iter()):
        if node.tag in {qn('w:bookmarkStart'), qn('w:bookmarkEnd'), qn('w:commentRangeStart'),
                        qn('w:commentRangeEnd'), qn('w:commentReference'), qn('w:instrText')}:
            node.getparent().remove(node)
    for field in fields:
        paragraph = mapping[paragraph_lookup[field['paragraph_id']]]
        # Retain table/textbox geometry; source text never becomes public output.
        value = values.get('_paragraph_values', {}).get(field['paragraph_id'], values[field['field']])
        if field['field'] in {'student_name', 'student_class', 'student_number', 'blank'}:
            from .template_fixed_fields import restore_fixed_runs
            if restore_fixed_runs(paragraph_lookup[field['paragraph_id']], paragraph):
                continue
        if trace_ids and field['field'] == 'blank' and not value:
            from .template_fixed_fields import grade_heading
            value = grade_heading(paragraph_lookup[field['paragraph_id']], values.get('_spec') or {})
        if field['field'] == 'section_title' and section_id:
            # Public section text already owns its label. Cancel source/style
            # list numbering so Word does not print a second section prefix.
            ppr = paragraph.get_or_add_pPr()
            ppr.get_or_add_numPr().get_or_add_numId().val = 0
            from .template_bookmarks import mark_node
            mark_node(paragraph, section_id)
        if value:
            run = Paragraph(paragraph, document).add_run(value)
            style = run_styles.get(paragraph_lookup[field['paragraph_id']])
            if style is not None:
                public_style = deepcopy(style)
                for hidden in list(public_style):
                    if hidden.tag in {qn('w:vanish'), qn('w:webHidden'), qn('w:specVanish')}:
                        public_style.remove(hidden)
                run._r.insert(0, public_style)
    if block.tag == qn('w:tbl'):
        for element in clone.iter(qn('w:p')):
            if not ''.join(element.itertext()).strip() and not element.xpath('.//w:drawing|.//w:pict'):
                paragraph = Paragraph(element, document)
                paragraph.paragraph_format.line_spacing = Pt(1)
                paragraph.paragraph_format.space_before = Pt(0)
                paragraph.paragraph_format.space_after = Pt(0)
    if any(f["field"] == "section_title" for f in fields):
        for paragraph in clone.iter(qn("w:p")):
            formatting = Paragraph(paragraph, document).paragraph_format
            formatting.keep_with_next = True
            formatting.keep_together = True
    return clone


def unique_drawing_ids(root):
    for index, node in enumerate(root.xpath('//*[local-name()="docPr" or local-name()="cNvPr"]'), 1):
        node.set('id', str(index))
        node.set('name', 'public-frame-' + str(index))
        for attr in ('descr', 'title'):
            node.attrib.pop(attr, None)
