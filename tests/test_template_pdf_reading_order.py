"""Physical PDF order preserves symbols, and missing/reversed symbols still fail."""
from io import BytesIO
from unittest import TestCase
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject
from services.draft_first.template_quality import pdf_body_text


def page_pdf(symbol_x=40, include_symbol=True):
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=100)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
    # Draw AE, CF, then a symbol at a position between them. Font stream order
    # differs from the visible order; '+' is ASCII to avoid fixture font mapping.
    chunks = ['BT /F1 12 Tf 20 50 Td (AE) Tj ET', 'BT /F1 12 Tf 55 50 Td (CF) Tj ET']
    if include_symbol:
        chunks.append(f'BT /F1 12 Tf {symbol_x} 50 Td (+) Tj ET')
    stream = DecodedStreamObject(); stream.set_data('\n'.join(chunks).encode())
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = BytesIO(); writer.write(output); return output.getvalue()


class ReadingOrder(TestCase):
    def test_font_stream_order_is_not_visible_order(self):
        data = page_pdf()
        self.assertNotIn('AE+CF', PdfReader(BytesIO(data)).pages[0].extract_text().replace('\n',''))
        self.assertIn('AE+CF', pdf_body_text(data, 1))

    def test_missing_or_visually_moved_symbol_is_not_repaired_by_expected_text(self):
        for data in (page_pdf(include_symbol=False), page_pdf(symbol_x=90)):
            self.assertNotIn('AE+CF', pdf_body_text(data, 1))
