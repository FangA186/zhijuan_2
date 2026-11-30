"""Read requirement documents without silently dropping non-text content."""
import io
import re
import zipfile

# Only content parts carry pictures; settings.xml styles and `<w:drawingGrid...>` are not content.
_CONTENT_PART = re.compile(r'word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$')
_PICTURE_MARKER = re.compile(rb'<w:(drawing|pict|object)(?=[\s/>])')


def docx_has_pictures(data):
    """True when a content part carries a picture, text box or embedded object."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        for name in package.namelist():
            if _CONTENT_PART.match(name) and _PICTURE_MARKER.search(package.read(name)):
                return True
    return False


def docx_text(data):
    from docx import Document
    from docx.table import Table
    doc = Document(io.BytesIO(data))
    def blocks(container):
        for item in container.iter_inner_content():
            if isinstance(item, Table):
                for row in item.rows:
                    yield ' | '.join(cell.text for cell in row.cells)
            else:
                yield item.text
    text = list(blocks(doc))
    for section in doc.sections:
        for part in (section.header, section.first_page_header, section.even_page_header,
                     section.footer, section.first_page_footer, section.even_page_footer):
            if not part.is_linked_to_previous:
                text.extend(blocks(part))
    return '\n'.join(line.strip() for line in text if line.strip())


def pdf_text(data):
    from .pdf_material import pages
    return '\n'.join(text for _, text, _ in pages(data) if text)
