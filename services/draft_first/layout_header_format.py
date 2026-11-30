"""Apply reviewed header formatting to a freshly cloned source frame."""
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from .formatting import paragraph_format

SOURCE_ID = '{urn:zhijuan:layout-review}source-paragraph-id'


def apply_header_format(frame, overrides, document):
    if not overrides:
        return
    paragraphs = {node.get(SOURCE_ID): node for node in frame.iter(qn('w:p'))}
    for paragraph_id, values in overrides.items():
        node = paragraphs.get(paragraph_id)
        if node is None:
            raise ValueError('复核修改的页眉段落不在当前卷头')
        paragraph_format(Paragraph(node, document), values)
    for node in frame.iter(qn('w:p')):
        node.attrib.pop(SOURCE_ID, None)
