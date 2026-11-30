from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from unittest import TestCase
from lxml import etree as ET
from tests.test_draft_container_binding import sample
from services.draft_first.template_inventory import template_inventory
from services.draft_first.template_headers import rebuild_frame_header


def mutate(raw,extra=None,external=False):
    output=BytesIO()
    with ZipFile(BytesIO(raw)) as source,ZipFile(output,'w',ZIP_DEFLATED) as result:
        for name in source.namelist():
            data=source.read(name)
            if external and name=='word/_rels/document.xml.rels':
                root=ET.fromstring(data);node=ET.SubElement(root,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship')
                node.attrib.update({'Id':'bad','Type':'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image','Target':'file:///not-accessed.png','TargetMode':'External'})
                data=ET.tostring(root)
            result.writestr(name,data)
        if extra:result.writestr(extra,b'nonexecuting fixture')
    return output.getvalue()


class Safety(TestCase):
    def test_macro_rejected_before_model_inventory(self):
        with self.assertRaisesRegex(ValueError,'宏'):
            template_inventory(mutate(sample()[0],extra='word/vbaProject.bin'))

    def test_external_relationship_rejected_even_when_unreferenced(self):
        with self.assertRaisesRegex(ValueError,'外部关系'):
            template_inventory(mutate(sample()[0],external=True))

    def test_zip_path_traversal_rejected(self):
        with self.assertRaisesRegex(ValueError,'非法路径'):
            template_inventory(mutate(sample()[0],extra='../outside.txt'))

    def test_xml_entity_declarations_are_rejected_without_resolving_them(self):
        raw=sample()[0];output=BytesIO()
        with ZipFile(BytesIO(raw)) as source,ZipFile(output,'w',ZIP_DEFLATED) as result:
            for name in source.namelist():
                data=source.read(name)
                if name=='word/document.xml':
                    data=data.replace(b'?>',b'?><!DOCTYPE w:document [<!ENTITY unused SYSTEM "file:///not-read">]>',1)
                result.writestr(name,data)
        with self.assertRaisesRegex(ValueError,'实体声明'):
            template_inventory(output.getvalue())
