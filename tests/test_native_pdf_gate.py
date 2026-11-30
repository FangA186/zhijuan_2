"""Actual PDF objects exercise native export hard gates without remote calls."""
from io import BytesIO
import unittest

from docx import Document
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import (DecodedStreamObject, DictionaryObject, NameObject,
    NumberObject)

from services.reference_layout.native_pdf_gate import inspect_pdf, validate_native_pdf
from tests.test_native_public_renderer import source


def pdf(text='Public question', *, width=595, pages=1, image_x=None):
    writer = PdfWriter()
    font = writer._add_object(DictionaryObject({NameObject('/Type'): NameObject('/Font'),
        NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')}))
    for _ in range(pages):
        page = writer.add_blank_page(width=width, height=842)
        resources = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
        commands = f'BT /F1 12 Tf 30 750 Td ({text}) Tj ET\n'.encode()
        if image_x is not None:
            image = DecodedStreamObject()
            image.set_data(b'\xff\x00\x00')
            image.update({NameObject('/Type'): NameObject('/XObject'), NameObject('/Subtype'): NameObject('/Image'),
                NameObject('/Width'): NumberObject(1), NameObject('/Height'): NumberObject(1),
                NameObject('/ColorSpace'): NameObject('/DeviceRGB'), NameObject('/BitsPerComponent'): NumberObject(8)})
            resources[NameObject('/XObject')] = DictionaryObject({NameObject('/Im1'): writer._add_object(image)})
            commands += f'q 30 0 0 30 {image_x} 700 cm /Im1 Do Q'.encode()
        page[NameObject('/Resources')] = resources
        stream = DecodedStreamObject()
        stream.set_data(commands)
        page[NameObject('/Contents')] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class NativePdfGateTests(unittest.TestCase):
    def test_real_text_and_geometry_pass_mechanical_only(self):
        report = validate_native_pdf(source('Public question'), pdf(), pdf())
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['internal_clipping_check'], 'REVIEW')

    def test_changed_pages_size_and_missing_text_fail(self):
        for rendered, code in [(pdf(pages=2), 'NATIVE_PAGE_COUNT_CHANGED'),
                (pdf(width=600), 'NATIVE_PAGE_SIZE_CHANGED'),
                (pdf(text='Public'), 'NATIVE_PUBLIC_TEXT_MISSING_IN_PDF')]:
            with self.subTest(code=code):
                self.assertIn(code, validate_native_pdf(source('Public question'), rendered, pdf())['errors'])

    def test_actual_image_object_beyond_page_is_rejected(self):
        self.assertEqual(inspect_pdf(pdf(image_x=30))[0]['out_of_page_images'], 0)
        report = validate_native_pdf(source('Public question'), pdf(image_x=590), pdf())
        self.assertIn('NATIVE_IMAGE_OUT_OF_PAGE', report['errors'])

    def test_duplicate_characters_cannot_mask_missing_text(self):
        report = validate_native_pdf(source('Public question question'), pdf(), pdf())
        self.assertIn('NATIVE_PUBLIC_TEXT_MISSING_IN_PDF', report['errors'])

    def test_document_image_missing_from_pdf_fails(self):
        document = Document()
        document.add_paragraph('Public question')
        picture = BytesIO()
        Image.new('RGB', (2, 2), 'red').save(picture, format='PNG')
        picture.seek(0)
        document.add_picture(picture)
        output = BytesIO()
        document.save(output)
        report = validate_native_pdf(output.getvalue(), pdf(), pdf())
        self.assertIn('NATIVE_IMAGE_MISSING_IN_PDF', report['errors'])
