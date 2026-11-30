"""Explicit default document styles, distinct from inherited reference styles."""
from docx.oxml.ns import qn
from docx.shared import Pt


def standard_typography(document, east_asia='宋体'):
    for name, size in [('Normal',11),('Title',16),('Heading 1',12),('Heading 2',11),('Footer',9)]:
        style=document.styles[name]
        fonts=style.element.get_or_add_rPr().get_or_add_rFonts()
        fonts.attrib.clear()
        for script in ('ascii','hAnsi','cs'):
            fonts.set(qn('w:'+script),'Times New Roman')
        fonts.set(qn('w:eastAsia'),east_asia)
        style.font.size=Pt(size)
        style.paragraph_format.space_after=Pt(3 if name=='Normal' else 6)
        style.paragraph_format.line_spacing=1.1


def english_document(spec, title):
    return '英语' in title or 'english' in title.lower() or any(
        '英语' in (book.get('dims') or {}).values()
        for book in (spec.get('curriculum_selection') or {}).get('textbooks', []))
