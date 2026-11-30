from copy import deepcopy
from io import BytesIO
from unittest import TestCase
from docx import Document
from tests.draft_fixture import paper_document, node
from services.draft_first.document import apply_proposal
from services.draft_first.validation import DraftValidationError
from services.draft_first.formatting import apply_document_format
from services.draft_first.docx_helpers import node_bookmark
from services.draft_first.node_bookmarks import add_bookmark


def proposal(doc, operations, targets=None):
    return {'intent':'MODIFY','base_content_revision':doc['revision'],
            'target_node_ids':targets if targets is not None else [n['node_id'] for n in doc['nodes']],
            'operations':operations}


class FinalDocumentFormatTests(TestCase):
    def test_formatting_is_versioned_and_unrelated_content_preserved(self):
        doc=paper_document()
        result=apply_proposal(doc,proposal(doc,[
            {'op':'set_document_format','format':{'font_size_pt':14,'footer_alignment':'center'}},
            {'op':'set_format','node_id':'q1','format':{'alignment':'right'}}]))
        self.assertEqual(result['document']['revision'],2)
        self.assertEqual(doc['revision'],1)
        self.assertEqual(result['document']['format']['font_size_pt'],14)
        self.assertEqual(result['document']['nodes'][1]['format']['alignment'],'right')
        self.assertEqual(result['document']['nodes'][2],doc['nodes'][2])
        self.assertEqual({d['op'] for d in result['diff']},{'set_format','set_document_format'})

    def test_scope_invalid_style_and_private_content_rejected(self):
        doc=paper_document()
        with self.assertRaises(DraftValidationError):
            apply_proposal(doc,proposal(doc,[{'op':'set_document_format','format':{'bold':True}}],['q1']))
        for style in [{'font_size_pt':999},{'alignment':'expression()'},{'header_text':'答案：A'}]:
            with self.subTest(style=style),self.assertRaises(DraftValidationError):
                apply_proposal(doc,proposal(doc,[{'op':'set_document_format','format':style}]))

    def test_insert_move_delete_and_title(self):
        doc=paper_document()
        result=apply_proposal(doc,proposal(doc,[
            {'op':'set_title','text':'调整后的试卷'},
            {'op':'insert_node','node':node('note','paragraph','s',100,'新增说明')},
            {'op':'move_node','node_id':'note','parent_id':'s','order':0},
            {'op':'delete_node','node_id':'q2'}]))
        updated=result['document']
        self.assertEqual(updated['title'],'调整后的试卷')
        self.assertEqual(next(n for n in updated['nodes'] if n['node_id']=='note')['order'],0)
        self.assertNotIn('q2',{n['node_id'] for n in updated['nodes']})
        self.assertNotIn('p2',{n['node_id'] for n in updated['nodes']})

    def test_rendered_format_inherits_from_section(self):
        content=paper_document()
        content['nodes'][0]['format']={'font_size_pt':16,'alignment':'center'}
        doc=Document()
        paragraph=doc.add_paragraph('第一题')
        add_bookmark(paragraph._p,'q1')
        apply_document_format(doc,content)
        self.assertEqual(paragraph.runs[0].font.size.pt,16)
        self.assertEqual(int(paragraph.alignment),1)

    def test_null_fields_leave_existing_format(self):
        doc=paper_document();doc['format']={'font_size_pt':12,'bold':True}
        result=apply_proposal(doc,proposal(doc,[{'op':'set_document_format','format':{'font_size_pt':14,'bold':None}}]))
        self.assertEqual(result['document']['format'],{'font_size_pt':14,'bold':True})

    def test_pure_visual_change_preserves_scores_but_new_text_does_not(self):
        from tests.draft_fixture import scoring_plan
        from services.draft_first.formatting_scoring import scoring_after_format
        doc=paper_document()
        changed=apply_proposal(doc,proposal(doc,[{'op':'set_document_format','format':{'font_size_pt':14}}]))
        plan=scoring_after_format(scoring_plan(),doc,changed['document'],changed['diff'])
        self.assertEqual(plan['content_revision'],2)
        self.assertEqual(plan['items'],scoring_plan()['items'])
        changed=apply_proposal(doc,proposal(doc,[{'op':'replace_text','node_id':'q1','text':'新题'}]))
        self.assertIsNone(scoring_after_format(scoring_plan(),doc,changed['document'],changed['diff']))

    def test_standard_student_entry_applies_format(self):
        from services.draft_first.render_student import student_docx
        doc={'schema_version':1,'mode':'draft_first_v1','revision':1,'title':'样卷',
             'status':'EDITABLE_DRAFT','completeness_issues':[],
             'format':{'font_size_pt':14,'line_spacing':1.2},
             'nodes':[node('s','section',None,0,'试题'),node('q','question','s',0,'计算8+7')]}
        raw=student_docx(doc,{'duration_minutes':40},None,{},None,confirmed=False)
        paragraph=next(p for p in Document(BytesIO(raw)).paragraphs if '8+7' in p.text)
        self.assertEqual(paragraph.runs[0].font.size.pt,14)
        self.assertEqual(paragraph.paragraph_format.line_spacing,1.2)

    def test_footer_centering_is_explicit_and_keeps_other_callers(self):
        from lxml import etree as E
        from services.reference_layout.native_text import footer_fields
        from services.reference_layout.native_model import NS,q
        original=E.fromstring(('<w:ftr xmlns:w="'+NS['w']+'"><w:p><w:pPr>'
                              '<w:jc w:val="right"/><w:ind w:left="300"/></w:pPr></w:p></w:ftr>').encode())
        default=deepcopy(original)
        footer_fields(default)
        self.assertEqual(default.find('.//w:jc',NS).get(q('val')),'right')
        footer_fields(original,centered=True)
        self.assertEqual(original.find('.//w:jc',NS).get(q('val')),'center')
        self.assertEqual(original.find('.//w:ind',NS).get(q('left')),'0')

    def test_cloze_respects_individual_choice_layout_and_number_style(self):
        from services.draft_first.render_student import student_docx
        material=node('m','shared_material','s',0,'33. ____ 34. ____')
        material['source_refs']=['presentation:cloze']
        nodes=[node('s','section',None,0,'完形填空'),material]
        for index in [33,34]:
            question=node(f'q{index}','question','m',index,'')
            question['number_label']=str(index)
            if index==33:
                question['format']={'option_layout':'vertical','question_number_style':'chinese'}
            nodes.append(question)
            for order,label in enumerate(['A','B']):
                option=node(f'q{index}{label}','option',question['node_id'],order,label.lower())
                option['number_label']=label
                nodes.append(option)
        content={'schema_version':1,'mode':'draft_first_v1','revision':1,'title':'英语',
                 'status':'EDITABLE_DRAFT','completeness_issues':[],'nodes':nodes}
        raw=student_docx(content,{'duration_minutes':40},None,{},None,confirmed=False)
        table=Document(BytesIO(raw)).tables[0]
        self.assertEqual(table.cell(0,0).text,'第33题')
        self.assertEqual(table.cell(0,1).text.splitlines(),['A. a','B. b'])
        self.assertEqual(table.cell(1,1).text,'A. a')
        self.assertEqual(table.cell(1,2).text,'B. b')
