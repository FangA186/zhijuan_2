from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from unittest import TestCase
from lxml import etree as ET
from docx import Document
from tests.test_draft_template_render import inputs
from services.draft_first.template_inventory import template_inventory
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.render_template import render_template_docx
from services.draft_first.public_images import public_png
from PIL import Image,PngImagePlugin


class PrivateSource(TestCase):
    def test_hidden_deleted_and_comment_answers_do_not_enter_student_package(self):
        raw,content,binding=inputs();doc=Document(BytesIO(raw))
        doc.paragraphs[0].add_run('PRIVATE_HIDDEN_ANSWER').font.hidden=True
        from docx.oxml import OxmlElement
        deleted=OxmlElement('w:del');run=OxmlElement('w:r');text=OxmlElement('w:delText')
        text.text='PRIVATE_DELETED_ANSWER';run.append(text);deleted.append(run);doc.paragraphs[0]._p.append(deleted)
        buf=BytesIO();doc.save(buf);packed=BytesIO()
        with ZipFile(BytesIO(buf.getvalue())) as z,ZipFile(packed,'w',ZIP_DEFLATED) as out:
            for name in z.namelist():
                data=z.read(name)
                if name=='word/_rels/document.xml.rels':
                    root=ET.fromstring(data);ET.SubElement(root,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',Id='privateComment',Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments',Target='comments.xml');data=ET.tostring(root)
                out.writestr(name,data)
            out.writestr('word/comments.xml','<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:comment w:id="1"><w:p><w:r><w:t>PRIVATE_COMMENT_ANSWER</w:t></w:r></w:p></w:comment></w:comments>')
        raw=packed.getvalue();proposal=binding['proposal'];proposal['source_sha256']=template_inventory(raw)['source_sha256']
        binding=compile_container_binding(raw,content,proposal)
        output=render_template_docx(raw,binding,content,{'duration_minutes':60},None,{},None)
        with ZipFile(BytesIO(output)) as z:
            self.assertFalse(any(b'PRIVATE_' in z.read(name) for name in z.namelist()))
            self.assertNotIn('word/comments.xml',z.namelist())
        self.assertIn(content['title'],''.join(Document(BytesIO(output)).element.xpath('//w:t/text()')))

    def test_public_image_metadata_is_removed_without_changing_visible_pixels(self):
        image=Image.new('RGB',(40,30),'blue');info=PngImagePlugin.PngInfo();info.add_text('Answer','PRIVATE_IMAGE_ANSWER')
        raw=BytesIO();image.save(raw,'PNG',pnginfo=info)
        cleaned,width,height=public_png(raw.getvalue())
        self.assertNotIn(b'PRIVATE_IMAGE_ANSWER',cleaned);self.assertEqual((width,height),(40,30))
        self.assertEqual(Image.open(BytesIO(cleaned)).tobytes(),image.tobytes())
