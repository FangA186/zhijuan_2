"""Inert PDF previews validate page bounds, execution limits, and HTTP permissions."""
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from services.api.routes import template_search_routes as routes
from services.template_search.preview import render_pdf_page


def pdf_fixture():
    writer = PdfWriter()
    writer.add_blank_page(width=144, height=72)
    writer.add_blank_page(width=144, height=72)
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


class TemplatePdfPreviewTests(unittest.TestCase):
    def test_invalid_pages_and_non_pdf_never_start_renderer(self):
        with patch('services.template_search.preview.subprocess.run') as process:
            for content, page in [(b'not-pdf', 1), (pdf_fixture(), 0), (pdf_fixture(), 3)]:
                with self.subTest(page=page), self.assertRaises(ValueError):
                    render_pdf_page(content, page)
            process.assert_not_called()

    def test_renderer_receives_only_bounded_file_inputs_and_no_credentials(self):
        def render(command, **options):
            self.assertEqual(command[1:5], ['-f', '2', '-l', '2'])
            self.assertIn('1600', command)
            self.assertEqual(options['timeout'], 15)
            self.assertEqual(set(options['env']), {'PATH', 'HOME', 'TMPDIR'})
            self.assertEqual(Path(command[-2]).name, 'original.pdf')
            Path(command[-1] + '.png').write_bytes(b'\x89PNG\r\n\x1a\nfixture')
            return SimpleNamespace(returncode=0, stderr=b'')
        with patch('services.template_search.preview.shutil.which', return_value=__file__), \
                patch('services.template_search.preview.subprocess.run', side_effect=render):
            self.assertTrue(render_pdf_page(pdf_fixture(), 2).startswith(b'\x89PNG'))

    def test_font_rendering_failure_is_not_success_even_with_exit_zero_and_png(self):
        def failed_render(command, **options):
            Path(command[-1] + '.png').write_bytes(b'\x89PNG\r\n\x1a\nblank')
            return SimpleNamespace(returncode=0, stderr=b'Syntax Error: Missing language pack for Adobe-GB1')
        with patch('services.template_search.preview.shutil.which', return_value=__file__), \
                patch('services.template_search.preview.subprocess.run', side_effect=failed_render), \
                self.assertRaisesRegex(RuntimeError, '字体'):
            render_pdf_page(pdf_fixture(), 1)

    def test_http_preview_stays_teacher_only_and_uses_saved_original(self):
        app = FastAPI()
        app.include_router(routes.router)
        endpoint = '/v1/exams/templates/template/assets/asset/pages/2'
        with patch.object(routes.TemplateService, 'read_asset', return_value=({'media_type': 'application/pdf'}, b'%PDF-test')), \
                patch.object(routes, 'render_pdf_page', return_value=b'\x89PNG-test') as render:
            response = TestClient(app).get(endpoint)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['content-type'], 'image/png')
            render.assert_called_once_with(b'%PDF-test', 2)
            self.assertEqual(TestClient(app, client=('203.0.113.4', 80)).get(endpoint).status_code, 403)


if __name__ == '__main__':
    unittest.main()
