from io import BytesIO
from zipfile import ZipFile
from unittest import TestCase
from docx import Document
from lxml import etree as ET
from tests.test_draft_template_render import inputs
from services.draft_first.render_template import render_template_docx
from services.draft_first.docx_helpers import node_bookmark


class Bookmarks(TestCase):
    def test_every_current_public_node_survives_source_sanitization_with_unique_id(self):
        raw,content,binding=inputs()
        out=render_template_docx(raw,binding,content,{'duration_minutes':60},None,{},None)
        doc=Document(BytesIO(out))
        names=doc.element.xpath('//w:bookmarkStart/@w:name')
        self.assertEqual(set(names),{node_bookmark(n['node_id']) for n in content['nodes']})
        ids=doc.element.xpath('//w:bookmarkStart/@w:id')
        self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(ids,doc.element.xpath('//w:bookmarkEnd/@w:id'))
        with ZipFile(BytesIO(out)) as package:
            xml=package.read('word/document.xml')
            self.assertNotIn(b'public-render-runtime',xml)
            root=ET.fromstring(xml)
            ignorable=root.get('{http://schemas.openxmlformats.org/markup-compatibility/2006}Ignorable','').split()
            self.assertTrue(all(prefix in root.nsmap for prefix in ignorable))
