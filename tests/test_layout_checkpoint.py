from unittest import TestCase
from services.draft_first.layout_checkpoint import render_checkpoint


class Checkpoint(TestCase):
    def test_applied_candidate_and_previews_survive_before_final_review(self):
        base={'content_revision':1,'binding_hash':'old'}
        first={'candidate_sha256':'a'*64,'previews':[{'storage_key':'before.docx'}],
               'quality':{'status':'PASS'},'review_pdf_bytes':{'output':b'not-json'}}
        job=render_checkpoint({},first,base,0)
        compiled={**base,'binding_hash':'new','visual_edits':[{'target':'node','id':'q','format':{'font_size_pt':12}}]}
        second={**first,'candidate_sha256':'b'*64,'previews':[{'storage_key':'after.docx'}]}
        saved=render_checkpoint(job,second,compiled,1)
        self.assertEqual(saved['compiled_candidate'],compiled)
        self.assertEqual(saved['preview_candidate']['previews'],second['previews'])
        self.assertNotIn('review_pdf_bytes',saved['preview_candidate'])
        self.assertEqual(len(saved['render_history']),2)
        again=render_checkpoint(saved,second,compiled,1)
        self.assertEqual(len(again['render_history']),2)
        self.assertEqual(saved['render_history'][0]['previews'][0]['storage_key'],'before.docx')
