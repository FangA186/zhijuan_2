"""Native framework + dynamic public content, without source question or answer text."""
from io import BytesIO
from zipfile import ZipFile
from unittest import TestCase
from docx import Document
from tests.test_draft_container_binding import sample
from tests.test_draft_native_bridge import content as base_content, scoring
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.render_template import render_template_docx


def inputs(multiple=False):
    raw, _, proposal = sample(multiple)
    content = base_content()
    content['nodes'][0]['node_id'] = 'different-alpha'
    for node in content['nodes'][1:]:
        if node['parent_id'] == 's1':
            node['parent_id'] = 'different-alpha'
    content['nodes'].append({'node_id':'different-beta','kind':'section','parent_id':None,
        'order':1,'number_label':'二','text':'阅读','asset':None,'source_refs':[]})
    content['nodes'].append({'node_id':'reading','kind':'paragraph','parent_id':'different-beta',
        'order':0,'number_label':None,'text':'当前公开阅读正文完整保留','asset':None,'source_refs':[]})
    binding = compile_container_binding(raw, content, proposal)
    return raw, content, binding


class RenderTemplate(TestCase):
    def test_dynamic_sections_keep_native_tables_and_remove_old_content(self):
        raw, content, binding = inputs()
        result = render_template_docx(raw, binding, content, {'duration_minutes':90}, None, {}, None)
        document = Document(BytesIO(result))
        self.assertEqual(len(document.tables), 2)
        text = '\n'.join(document.element.xpath('//w:t/text()'))
        self.assertIn('当前公开阅读正文完整保留',text)
        self.assertIn('读音',text)
        self.assertNotIn('原学校',text)
        self.assertNotIn('原题',text)
        self.assertNotIn('原第一大题',text)
        self.assertNotIn('分）',text)
        with ZipFile(BytesIO(result)) as package:
            self.assertNotIn(b'MS Gothic',package.read('word/styles.xml'))
            self.assertNotIn(b'Songti SC',package.read('word/styles.xml'))

    def test_scored_uses_current_scores(self):
        raw, content, binding = inputs()
        result = render_template_docx(raw,binding,content,{'duration_minutes':90},scoring(),{},None,confirmed=True)
        text=''.join(Document(BytesIO(result)).element.xpath('//w:t/text()'))
        self.assertIn('（2分）',text)
        self.assertIn('（3分）',text)
        self.assertIn('（5分）',text)

    def test_source_sections_survive(self):
        raw,content,binding=inputs(True)
        result=render_template_docx(raw,binding,content,{'duration_minutes':90},None,{},None)
        self.assertEqual(len(Document(BytesIO(result)).sections),2)

    def test_stale_content_rejected_before_render(self):
        raw,content,binding=inputs()
        content['nodes'][-1]['text']='修改后'
        with self.assertRaisesRegex(ValueError,'已过期'):
            render_template_docx(raw,binding,content,{'duration_minutes':90},None,{},None)
