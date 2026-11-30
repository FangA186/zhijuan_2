from io import BytesIO
from hashlib import sha256
from unittest import TestCase
from types import SimpleNamespace
from copy import deepcopy
from docx import Document
from docx.shared import Pt
from PIL import Image
from tests.test_draft_template_render import inputs
from services.draft_first.template_inventory import template_inventory
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.render_template import render_template_docx


class ImageFlow(TestCase):
    def test_source_exact_line_height_does_not_clip_current_public_image(self):
        raw,content,binding=inputs();source=Document(BytesIO(raw));source.paragraphs[1].paragraph_format.line_spacing=Pt(12)
        buf=BytesIO();source.save(buf);raw=buf.getvalue()
        image=BytesIO();Image.new('RGB',(320,180),'blue').save(image,'PNG');data=image.getvalue()
        content['nodes'].append({'node_id':'fig','kind':'image','parent_id':'q2','order':1,'text':'','number_label':None,
            'asset':{'asset_id':'image','sha256':sha256(data).hexdigest(),'media_type':'image/png','alt_text':'Blue figure'},'source_refs':[]})
        proposal=deepcopy(binding['proposal']);proposal['source_sha256']=template_inventory(raw)['source_sha256']
        binding=compile_container_binding(raw,content,proposal)
        output=render_template_docx(raw,binding,content,{'duration_minutes':60},None,{'image':{'storage_key':'public'}},SimpleNamespace(read=lambda _:data))
        doc=Document(BytesIO(output));paragraph=next(p for p in doc.paragraphs if p._p.xpath('.//a:blip'))
        self.assertEqual(paragraph.paragraph_format.line_spacing,1.0)
        self.assertEqual(len(doc.inline_shapes),1)
