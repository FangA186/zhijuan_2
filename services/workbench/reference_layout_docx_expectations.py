"""Collect visible source DOCX text expected after replacement."""
from io import BytesIO
from docx import Document


def _text(part):
    values = [paragraph.text for paragraph in part.paragraphs if paragraph.text]
    for table in part.tables:
        values.extend(cell.text for row in table.rows for cell in row.cells if cell.text)
    return values


def expected_source_text(source_docx, page_count):
    document = Document(BytesIO(source_docx))
    values = [paragraph.text for paragraph in document.paragraphs if paragraph.text]
    for table in document.tables:
        values.extend(cell.text for row in table.rows for cell in row.cells if cell.text)
    if len(document.sections) == 1:
        section = document.sections[0]
        for number in range(1, page_count + 1):
            if number == 1 and section.different_first_page_header_footer:
                header, footer = section.first_page_header, section.first_page_footer
            elif number % 2 == 0 and document.settings.odd_and_even_pages_header_footer:
                header, footer = section.even_page_header, section.even_page_footer
            else:
                header, footer = section.header, section.footer
            values.extend(_text(header)); values.extend(_text(footer))
    return "\n".join(values)
