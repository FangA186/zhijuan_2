import io
import unittest
import zipfile

from services.workbench.uploads import DOCX_MEDIA, normalize_docx_packages

EXTERNAL = ('<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/image" Target="file:///D:\\qq\\Image2.png" TargetMode="External"/>')
EMBEDDED = ('<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/image" Target="media/image1.png"/>')


def _rels(*entries: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + ''.join(entries) + '</Relationships>')


def _docx(header: str | None = None, rels: str | None = None, document: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        archive.writestr('word/document.xml', document or
                         '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
        if header is not None:
            archive.writestr('word/header1.xml', header)
        if rels is not None:
            archive.writestr('word/_rels/header1.xml.rels', rels)
    return buffer.getvalue()


def _payload(data: bytes) -> dict:
    return {'filename': 'paper.docx', 'media_type': DOCX_MEDIA, 'bytes': data}


REDUNDANT_VML_HEADER = ('<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
                        ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
                        ' xmlns:v="urn:schemas-microsoft-com:vml">'
                        '<w:pict><v:shape id="logo"><v:imagedata r:id="rId1" r:href="rId9"/></v:shape></w:pict>'
                        '</w:hdr>')
class NormalizeLinkedDocxTests(unittest.TestCase):
    def test_redundant_vml_link_is_removed_and_reported(self):
        payload = _payload(_docx(REDUNDANT_VML_HEADER, _rels(EMBEDDED, EXTERNAL)))
        repairs = normalize_docx_packages([payload])
        self.assertIn('paper.docx', repairs)
        self.assertEqual(len(repairs['paper.docx']), 1)
        with zipfile.ZipFile(io.BytesIO(payload['bytes'])) as archive:
            header = archive.read('word/header1.xml').decode()
            rels = archive.read('word/_rels/header1.xml.rels').decode()
        self.assertNotIn('r:href', header)
        self.assertIn('r:id="rId1"', header)
        self.assertNotIn('TargetMode="External"', rels)
        self.assertIn('media/image1.png', rels)

    def test_external_only_image_still_stops_the_upload(self):
        header = ('<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
                  ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
                  ' xmlns:v="urn:schemas-microsoft-com:vml">'
                  '<w:pict><v:shape id="logo"><v:imagedata r:href="rId9"/></v:shape></w:pict></w:hdr>')
        with self.assertRaises(ValueError) as caught:
            normalize_docx_packages([_payload(_docx(header, _rels(EXTERNAL)))])
        message = str(caught.exception)
        self.assertIn('paper.docx', message)
        self.assertIn('外部链接', message)

    def test_clean_docx_is_left_untouched(self):
        payload = _payload(_docx())
        before = payload['bytes']
        self.assertEqual(normalize_docx_packages([payload]), {})
        self.assertIs(payload['bytes'], before)

    def test_non_docx_files_are_not_inspected(self):
        payload = {'filename': 'scan.pdf', 'media_type': 'application/pdf', 'bytes': b'%PDF-1.4'}
        self.assertEqual(normalize_docx_packages([payload]), {})
        self.assertEqual(payload['bytes'], b'%PDF-1.4')


if __name__ == '__main__':
    unittest.main()
