"""Source identity and Word availability are independent of server PDF fonts."""
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from docx import Document
from docx.oxml.ns import qn
from services.draft_first.docx_helpers import as_bytes
from services.draft_first.template_fonts import apply_font_profile
from services.template_documents.font_requirements import required_faces, assert_render_fonts, MissingRenderFonts


class ExactFonts(TestCase):
    def sample(self):
        d = Document()
        r = d.add_paragraph().add_run('中文 ABC')
        r.font.name = 'Times New Roman'
        r._r.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        return as_bytes(d)

    def test_word_keeps_script_fonts_theme_and_font_table(self):
        raw = self.sample()
        with ZipFile(BytesIO(raw)) as old, ZipFile(BytesIO(apply_font_profile(raw))) as new:
            self.assertEqual(old.namelist(), new.namelist())
            for name in old.namelist():
                self.assertEqual(old.read(name), new.read(name), name)
        self.assertEqual(required_faces(raw), ['Times New Roman', '宋体'])

    def test_missing_font_never_accepts_lookalike(self):
        with patch('shutil.which', return_value='/tool/fc-match'), patch('subprocess.run',
                return_value=SimpleNamespace(stdout='Songti SC,宋体-简\n')):
            with self.assertRaisesRegex(MissingRenderFonts, '服务器缺少原字体'):
                assert_render_fonts(self.sample(), {})
        self.assertIn('宋体'.encode(), ZipFile(BytesIO(apply_font_profile(self.sample()))).read('word/document.xml'))

    def test_exact_localized_names_are_accepted(self):
        with patch('shutil.which', return_value='/tool/fc-match'), patch('subprocess.run',
                side_effect=[SimpleNamespace(stdout='Times New Roman\n'), SimpleNamespace(stdout='SimSun,宋体\n')]):
            assert_render_fonts(self.sample(), {})

    def test_missing_server_fonts_leave_downloadable_word_and_review(self):
        """Word-only in-place output never waits for server PDF fonts."""
        from hashlib import sha256
        from services.draft_first.layout_worker import run_layout_job
        from tests.word_inplace_fixtures import content, source_docx, spec
        from tests.test_layout_word_only import Drafts, Jobs, Store
        source = source_docx()
        job = {'job_id': 'job', 'session_id': 'sid', 'version': 1, 'status': 'QUEUED',
               'attempts': [], 'input': {
                   'source': {'storage_key': 'source', 'sha256': sha256(source).hexdigest()},
                   'content': content(), 'spec': spec(), 'scoring': None, 'assets': {},
                   'format': 'word'}}
        jobs, store = Jobs(job), Store(source)
        with patch('services.draft_first.layout_worker.DraftRepository', Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store), \
             patch('services.draft_first.docx_helpers.pdf_from_docx',
                   side_effect=MissingRenderFonts('缺少宋体')) as pdf, \
             patch('services.template_documents.font_requirements.assert_render_fonts',
                   side_effect=MissingRenderFonts('缺少宋体')):
            run_layout_job('job', repository=jobs, runtime=None)
        self.assertEqual(pdf.call_count, 0)
        result = jobs.job['result']
        self.assertEqual(result['quality']['status'], 'REVIEW')
        self.assertEqual([asset['storage_key'].split('/')[-1] for asset in result['previews']],
                         ['layout-preview.docx'])
        self.assertIsNone(result['quality']['output_pages'])
        self.assertEqual(jobs.job['status'], 'COMPLETED')

    def test_word_artifact_saves_even_when_pdf_font_check_fails(self):
        from services.draft_first.artifact_worker import run_artifact_job
        from unittest.mock import Mock
        job={'status':'QUEUED','version':1,'input':{'kinds':['student_docx','student_pdf']}}
        jobs=Mock();jobs.get_by_job_id.return_value=job;jobs.replace.side_effect=lambda j,v:j
        drafts=Mock();store=Mock()
        with patch('services.draft_first.artifact_worker.DraftRepository',return_value=drafts), \
             patch('services.draft_first.artifact_worker._docx',return_value=self.sample()), \
             patch('services.draft_first.artifact_worker._save') as save, \
             patch('services.draft_first.artifact_worker.pdf_from_docx',side_effect=MissingRenderFonts('缺少宋体')) as pdf:
            run_artifact_job('job',repository=jobs,store=store)
        self.assertEqual(save.call_count,1)
        self.assertEqual(save.call_args.args[4],'student_docx')
        self.assertEqual(pdf.call_count,1)
        self.assertEqual(drafts.save_artifact.call_args.args[1],'student_pdf')
