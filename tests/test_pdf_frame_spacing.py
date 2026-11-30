from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E
from docx import Document
from docx.oxml.ns import qn
from services.draft_first.pdf_frame_spacing import pdf_frame_spacing


def source(caption='密封线内不得答题'):
    raw=BytesIO()
    Document().save(raw)
    output=BytesIO()
    with ZipFile(raw) as archive,ZipFile(output,'w',ZIP_DEFLATED) as target:
        for item in archive.infolist():
            data=archive.read(item.filename)
            if item.filename=='word/document.xml':
                root=E.fromstring(data)
                box=E.SubElement(root.find(qn('w:body')),qn('w:txbxContent'))
                p=E.SubElement(box,qn('w:p'))
                props=E.SubElement(p,qn('w:pPr'))
                E.SubElement(E.SubElement(props,qn('w:rPr')),qn('w:sz'),{qn('w:val'):'18'})
                for index,char in enumerate(caption):
                    run=E.SubElement(p,qn('w:r'))
                    E.SubElement(run,qn('w:t')).text=char
                    if index<len(caption)-1:
                        for _ in range(3):E.SubElement(run,qn('w:tab'))
                data=E.tostring(root)
            elif item.filename=='word/settings.xml':
                root=E.fromstring(data)
                node=root.find(qn('w:defaultTabStop'))
                node.set(qn('w:val'),'420')
                data=E.tostring(root)
            target.writestr(item,data)
    return output.getvalue()


class PdfFrameSpacingTests(TestCase):
    def test_known_caption_uses_source_tab_and_font_metrics_without_touching_input(self):
        raw=source()
        changed=pdf_frame_spacing(raw)
        self.assertNotEqual(raw,changed)
        with ZipFile(BytesIO(changed)) as z:
            root=E.fromstring(z.read('word/document.xml'))
        self.assertEqual(''.join(root.itertext()),('\u3000'*6).join('密封线内不得答题'))
        self.assertEqual(pdf_frame_spacing(changed),changed)

    def test_other_text_is_preserved(self):
        raw=source('其他说明文字')
        self.assertEqual(pdf_frame_spacing(raw),raw)
