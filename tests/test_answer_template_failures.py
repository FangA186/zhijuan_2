from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from pypdf import PdfWriter
from PIL import Image
from tests.test_draft_layout_worker import Jobs
from services.draft_first.artifact_worker import run_artifact_job
from services.draft_first.raster_reference import visual_pages


class AnswerTemplateFailures(TestCase):
    def test_rotated_pdf_uses_display_dimensions(self):
        writer=PdfWriter();writer.add_blank_page(width=400,height=600).rotate(90)
        out=BytesIO();writer.write(out)
        image=BytesIO();Image.new('RGB',(600,400),'white').save(image,format='PNG')
        store=SimpleNamespace(save=lambda *args:{'asset_id':'page','storage_key':'p','sha256':'a'*64,'media_type':'image/jpeg'})
        with patch('services.template_search.preview.render_pdf_page',return_value=image.getvalue()):
            result=visual_pages(out.getvalue(),'application/pdf',store,'test')
        self.assertEqual(result['page_size_pt'],[600,400])

    def test_known_answer_failure_finishes_card_and_keeps_student_rendering(self):
        job={'job_id':'j','session_id':'s','exam_id':'e','status':'QUEUED','version':1,
             'input':{'kinds':['student_docx','answer_sheet_docx'],'spec':{},'content':{},'assets':{}}}
        jobs=Jobs(job);saved=[]
        drafts=SimpleNamespace(start_artifacts=lambda job:None,save_artifact=lambda job,kind,**kw:saved.append((kind,kw.get('error'))))
        with patch('services.draft_first.artifact_worker.DraftRepository',return_value=drafts), \
             patch('services.draft_first.answer_template_render.ensure_answer_binding',side_effect=ValueError('bad template')), \
             patch('services.draft_first.artifact_worker._docx',return_value=b'docx'), \
             patch('services.draft_first.artifact_worker.apply_font_profile',side_effect=lambda raw:raw), \
             patch('services.draft_first.artifact_worker._save',side_effect=lambda drafts,jobs,store,job,kind,*args:saved.append((kind,None))):
            run_artifact_job('j',repository=jobs,store=SimpleNamespace(),runtime=SimpleNamespace())
        self.assertEqual(saved[0],('student_docx',None));self.assertIn('bad template',saved[1][1])

    def test_known_a3_scanner_dpi_is_not_silently_shrunk_to_a4(self):
        from services.draft_first.raster_reference import image_paper_width
        width,note=image_paper_width((3508,4961),(300,300))
        self.assertEqual(width,841.89);self.assertIsNone(note)
        width,note=image_paper_width((1000,1400),None)
        self.assertEqual(width,595.28);self.assertIn('A4',note)
