"""Footer reconstruction rejects unknown source behavior and copies only public metadata."""
import copy
from io import BytesIO
from zipfile import ZipFile
from unittest import TestCase, main
from unittest.mock import patch
from lxml import etree as ET
from services.reference_layout.native_model import q
from services.reference_layout.native_public_footer import restore_public_footer_frames, verify_public_footer_pdf
from services.reference_layout.native_public_footer_source import _source_footer

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL='http://schemas.openxmlformats.org/package/2006/relationships'
MC='http://schemas.openxmlformats.org/markup-compatibility/2006'
WP='http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'


def footer():
    root=ET.Element(q('ftr'),nsmap={'w':W,'r':R,'mc':MC,'wp':WP})
    p=ET.SubElement(root,q('p')); ET.SubElement(p,q('pPr'))
    for number in (1,2,None):
        run=ET.SubElement(p,q('r')); alt=ET.SubElement(run,'{'+MC+'}AlternateContent')
        for branch in ('Choice','Fallback'):
            parent=ET.SubElement(alt,'{'+MC+'}'+branch)
            if branch=='Choice':
                anchor=ET.SubElement(parent,'{'+WP+'}anchor')
                for key,value,relative in [('positionH',1000000,'margin'),('positionV',1000,'paragraph')]:
                    el=ET.SubElement(anchor,'{'+WP+'}'+key,relativeFrom=relative)
                    ET.SubElement(el,'{'+WP+'}posOffset').text=str(value)
                ET.SubElement(anchor,'{'+WP+'}extent',cx='1000000',cy='200000')
                parent=anchor
            box=ET.SubElement(parent,q('txbxContent')); bp=ET.SubElement(box,q('p'))
            ET.SubElement(bp,q('pPr'))
            ET.SubElement(ET.SubElement(bp,q('r')),q('t')).text=f'第{number}页 共 2 页' if number else ''
    for value in ['SOURCE PRIVATE TITLE','    ','SOURCE PRIVATE TITLE']:
        ET.SubElement(ET.SubElement(p,q('r')),q('t')).text=value
    return root


def package(root, external=False):
    document=ET.Element(q('document'),nsmap={'w':W,'r':R});body=ET.SubElement(document,q('body'))
    section=ET.SubElement(body,q('sectPr'));ET.SubElement(section,q('footerReference'),{q('type'):'default','{'+R+'}id':'r1'})
    ET.SubElement(section,q('pgMar'),{q('left'):'1000'})
    rels=ET.Element('{'+REL+'}Relationships');ET.SubElement(rels,'{'+REL+'}Relationship',Id='r1',
        Type=R+'/footer',Target='https://private.invalid' if external else 'footer1.xml',
        **({'TargetMode':'External'} if external else {}))
    out=BytesIO()
    with ZipFile(out,'w') as archive:
        for name,xml in [('word/document.xml',document),('word/_rels/document.xml.rels',rels),('word/footer1.xml',root)]:
            archive.writestr(name,ET.tostring(xml))
    return out.getvalue()


class NativePublicFooterTests(TestCase):
    def test_public_rebuild_removes_source_prose_and_fields_and_preserves_three_frames(self):
        source=package(footer())
        with patch('services.reference_layout.native_public_footer_source._title_origins',return_value=[(90,48),(400,48)]):
            output,report=restore_public_footer_frames(source,source,'新的公开学生试卷',converter=lambda _:b'pdf')
        with ZipFile(BytesIO(output)) as archive: xml=archive.read('word/footer1.xml')
        self.assertNotIn(b'SOURCE PRIVATE TITLE',xml)
        root=ET.fromstring(xml)
        self.assertEqual(len(root.xpath('//*[local-name()="anchor"]')),3)
        self.assertEqual(report['items'][0]['logical_page_labels'],[1,2])
        self.assertIn('新的公开学生试卷',''.join(root.itertext()))
        self.assertFalse(root.xpath('//*[local-name()="fldSimple" or local-name()="instrText"]'))

    def test_unknown_field_is_rejected(self):
        root=footer();ET.SubElement(root[0],q('fldSimple'),{q('instr'):'INCLUDETEXT secret'})
        with self.assertRaisesRegex(ValueError,'FIELD_UNSUPPORTED'): _source_footer(ET.tostring(root))

    def test_source_body_in_textbox_is_rejected(self):
        root=footer()
        for node in root.xpath('//*[local-name()="txbxContent"]')[:2]:
            node.find('.//'+q('t')).text='PRIVATE ANSWER'
        with self.assertRaisesRegex(ValueError,'NONPUBLIC_TEXTBOX'): _source_footer(ET.tostring(root))

    def test_mirror_disagreement_is_rejected(self):
        root=footer();root.xpath('//*[local-name()="txbxContent"]')[1].find('.//'+q('t')).text='第2页 共 2 页'
        with self.assertRaisesRegex(ValueError,'MIRROR_MISMATCH'): _source_footer(ET.tostring(root))

    def test_noncontiguous_source_page_sequence_is_rejected(self):
        root=footer()
        for node in root.xpath('//*[local-name()="t"]'):
            if node.text=='第2页 共 2 页':node.text='第3页 共 2 页'
        with self.assertRaisesRegex(ValueError,'PAGE_SEQUENCE_INVALID'):
            restore_public_footer_frames(package(root),package(root),'新的公开学生试卷',converter=lambda _:b'pdf')

    def test_external_relationship_is_rejected(self):
        source=package(footer(),external=True)
        with self.assertRaisesRegex(ValueError,'RELATION_UNSUPPORTED'):
            restore_public_footer_frames(source,source,'新的公开学生试卷',converter=lambda _:b'pdf')

    def test_simple_source_footer_retains_existing_sanitized_fallback(self):
        root=ET.Element(q('ftr'));ET.SubElement(ET.SubElement(ET.SubElement(root,q('p')),q('r')),q('t')).text='untrusted'
        source=package(root)
        output,report=restore_public_footer_frames(source,b'already sanitized','新的公开学生试卷',converter=lambda _:self.fail('no render needed'))
        self.assertEqual(output,b'already sanitized')
        self.assertEqual(report['status'],'NO_DUAL_SOURCE_FOOTER')

    def test_blank_pdf_cannot_pass_footer_verification(self):
        from pypdf import PdfWriter
        writer=PdfWriter();writer.add_blank_page(width=600,height=800);buf=BytesIO();writer.write(buf)
        with self.assertRaisesRegex(ValueError,'LOGICAL_LABELS_MISSING'):
            verify_public_footer_pdf(buf.getvalue(),{'status':'APPLIED','items':[]},'PublicTitle')

    def test_footer_relationship_part_external_target_is_rejected(self):
        source=package(footer());out=BytesIO()
        with ZipFile(BytesIO(source)) as original,ZipFile(out,'w') as target:
            for name in original.namelist():target.writestr(name,original.read(name))
            target.writestr('word/_rels/footer1.xml.rels',f'<Relationships xmlns="{REL}"><Relationship Id="x" TargetMode="External" Target="https://private.invalid"/></Relationships>')
        with self.assertRaisesRegex(ValueError,'RELATION_UNSUPPORTED'):
            restore_public_footer_frames(out.getvalue(),source,'新的公开学生试卷',converter=lambda _:b'pdf')

    def test_geometry_and_title_controls_are_rejected(self):
        root=footer();root.xpath('//*[local-name()="extent"]')[0].set('cx','0')
        with self.assertRaisesRegex(ValueError,'GEOMETRY_INVALID'): _source_footer(ET.tostring(root))
        with self.assertRaisesRegex(ValueError,'TITLE_INVALID'):
            restore_public_footer_frames(b'',b'','题\n目',converter=lambda _:b'pdf')


if __name__=='__main__':main()
