from unittest import TestCase
from unittest.mock import patch, Mock
from types import SimpleNamespace
from docx import Document
from services.template_documents.source_pdf import pdf_pages
from services.draft_first.reference_integrity import assert_reference_integrity
from services.draft_first.reference_contract import reference_contract, validate_reference_contract
from services.draft_first.composite_render import render_composite


def node(identifier, kind, parent, text='', refs=None, label=None):
    return {'node_id':identifier,'kind':kind,'parent_id':parent,'text':text,
            'source_refs':refs or [],'number_label':label,'order':0}


class CompositeRepair(TestCase):
    def test_pdf_with_native_text_and_no_image_objects_still_gets_visual_ocr(self):
        page=SimpleNamespace(mediabox=SimpleNamespace(width=600,height=800),images=[],
                             extract_text=lambda **kw:'21. Native editable question')
        store=Mock();store.save.return_value={'asset_id':'preview'}
        with patch('services.template_documents.source_pdf.PdfReader',return_value=SimpleNamespace(is_encrypted=False,pages=[page])), \
             patch('services.template_documents.source_pdf.pdf_text_pages',return_value=['21. Native editable question']), \
             patch('services.template_documents.source_pdf.render_pdf_page',return_value=b'png'), \
             patch('services.template_documents.source_pdf.ocr_image',return_value='8. Visible outlined question\n21. Native editable question') as ocr:
            pages,segments,_,errors=pdf_pages(b'pdf',{'asset_id':'source'},'t',store,deadline=10**20,prefix='p')
        self.assertEqual(ocr.call_count,1)
        self.assertTrue(pages[0]['mixed_page_ocr'])
        self.assertTrue(any('8. Visible' in s['text'] for s in segments))
        self.assertFalse(errors)

    def test_reference_missing_questions_blocks_but_deferred_scores_do_not(self):
        assert_reference_integrity({'unresolved':[{'field':'score_x100','reason':'分值待确认'}]})
        with self.assertRaisesRegex(ValueError,'完整识别'):
            assert_reference_integrity({'unresolved':[{'field':'missing_questions','reason':'漏读第8至20题'}]})

    def test_reference_count_and_identity_cannot_drift(self):
        contract=reference_contract({'sections':[{'id':'s','title':'单选','questions':[
            {'id':'q1','kind':'single_choice','number_label':'1','children':[]}]}]})
        paper={'nodes':[node('s','section',None,refs=['reference-section:s']),
            node('q','question','s',refs=['reference-question:q1'],label='1'),
            node('a','option','q','A'),node('b','option','q','B')]}
        validate_reference_contract(paper,contract)
        paper['nodes'][1]['source_refs']=[]
        with self.assertRaisesRegex(ValueError,'唯一reference-question'):
            validate_reference_contract(paper,contract)

    def test_cloze_keeps_passage_and_puts_choices_on_one_table_row(self):
        s=node('s','section',None,'完形填空');m=node('m','shared_material','s','He 1. ______ home.')
        q=node('q','question','m','He ______ home.',label='1')
        options=[node('a','option','q','went',label='A'),node('b','option','q','go',label='B')]
        content={'nodes':[s,m,q,*options]};doc=Document()
        self.assertTrue(render_composite(doc,content,m,{}))
        self.assertEqual(len(doc.tables),1)
        self.assertEqual([c.text for c in doc.tables[0].rows[0].cells],['1.','A. went','B. go'])
        self.assertEqual([p.text for p in doc.paragraphs],['He 1. ______ home.'])
        self.assertEqual(len(doc.element.xpath('//w:bookmarkStart')),4)
        q['text']='A separate unique question';doc=Document()
        self.assertFalse(render_composite(doc,content,m,{}));self.assertFalse(doc.paragraphs)

    def test_declared_count_resolution_is_explicit_and_keeps_source_missing_visible(self):
        from services.draft_first.reference_policy import prepare_reference_contract
        structure={'sections':[{'id':'s','title':'单选（共2小题）','questions':[
            {'id':'q1','number_label':'21','kind':'multiple_choice','response_format':'standalone_choice','children':[]},
            {'id':'q2','number_label':'22','kind':None,'response_format':None,'children':[]}]}], 'unresolved':[]}
        with self.assertRaisesRegex(ValueError,'明确选择'):
            prepare_reference_contract(structure)
        plan=prepare_reference_contract(structure,'declared_slots')
        self.assertEqual([q['number_label'] for q in plan[0]['questions']],['1','2'])
        self.assertEqual(plan[0]['questions'][1]['ref'],'planned-question:q2')
        self.assertTrue(plan[0]['questions'][1]['source_missing'])
        self.assertIsNone(structure['sections'][0]['questions'][1]['kind'])
        known=prepare_reference_contract(structure,'known_only')
        self.assertEqual([q['number_label'] for q in known[0]['questions']],['21'])

    def test_phrase_bank_cannot_degrade_to_single_words(self):
        contract=[{'ref':'reference-section:s','title':'词汇','instructions':'根据所给短语填空，每空一词，有两项多余',
                   'questions':[{'ref':'reference-question:q','number_label':'1','kind':'vocabulary_fill',
                                 'response_format':'word_bank_fill','material_group_id':'g'}]}]
        paper={'nodes':[node('s','section',None,refs=['reference-section:s']),
            node('m','shared_material','s','|improve|achieve|\n|avoid| |'),
            node('q','question','m','We ___ ___ ___ the activity.',refs=['reference-question:q'],label='1')]}
        with self.assertRaisesRegex(ValueError,'短语词库'):
            validate_reference_contract(paper,contract)
        paper['nodes'][1]['text']='|look forward to|take part in|\n|pay attention to| |'
        validate_reference_contract(paper,contract)

        paper['nodes'][2]['text']='We ___ the activity.'
        with self.assertRaisesRegex(ValueError,'独立空'):
            validate_reference_contract(paper,contract)

    def test_letter_answer_lines_stay_before_the_given_signoff(self):
        from services.draft_first.letter_layout import render_letter
        d=Document();d._draft_english=True
        question=node('q','question','s','Write an email.\nDear Chris,\n\nYours,\nLi Hua')
        space=node('a','answer_space','q','________\n________')
        self.assertTrue(render_letter(d,{'nodes':[question,space]},question,{}))
        self.assertIn('Dear Chris,',d.paragraphs[0].text)
        self.assertEqual(d.paragraphs[1].text,space['text'])
        self.assertEqual(d.paragraphs[2].text,'Yours,\nLi Hua')
