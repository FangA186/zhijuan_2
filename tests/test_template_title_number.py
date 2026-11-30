import unittest
from docx import Document
from services.draft_first.template_title_layout import title_paragraph_values
from services.draft_first.template_fields import clone_frame
from services.draft_first.template_choice_layout import configure_reference_options
from services.draft_first.render_student import _render_node

class TitleNumber(unittest.TestCase):
    def test_two_lines_keep_current_text_and_source_paragraphs(self):
        doc=Document();a=doc.add_paragraph('旧年份检测')._p;b=doc.add_paragraph('数学试题卷')._p
        fields=[{'paragraph_id':'p0','field':'title'},{'paragraph_id':'p1','field':'blank'}]
        plan={'source_blocks':[{'role':'header','fields':fields}]}
        values=title_paragraph_values(plan,{'p0':a,'p1':b},'新年份检测 数学试题卷')
        self.assertEqual(values,{'p0':'新年份检测','p1':'数学试题卷'})
        clone=clone_frame(b,{'p1':b},[fields[1]],{'blank':'','_paragraph_values':values},doc)
        self.assertEqual(''.join(clone.xpath('.//w:t/text()')),'数学试题卷')
        self.assertEqual(title_paragraph_values(plan,{'p0':a,'p1':b},'不同标题'),{})
    def test_source_numbering_used_and_explicit_override_kept(self):
        doc=Document();blocks={str(i):doc.add_paragraph(f'{i}．旧题')._p for i in range(1,5)}
        configure_reference_options(doc,blocks,{'source_blocks':[{'block_id':i,'role':'replaced_content'} for i in blocks]}, {'body':{}})
        node={'node_id':'q','kind':'question','number_label':'7','text':'新题','parent_id':None,'order':0}
        _render_node(doc,{'nodes':[node]},node,{},None,{})
        self.assertEqual(doc.paragraphs[-1].text,'7． 新题')
        node['format']={'question_number_style':'chinese'}
        _render_node(doc,{'nodes':[node]},node,{},None,{})
        self.assertTrue(doc.paragraphs[-1].text.startswith('第7题'))
