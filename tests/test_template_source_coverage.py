"""Physical DOCX source preservation and renderer isolation, without model calls."""
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from services.template_documents.source_conversion import _check_docx, isolated_command
from services.template_documents.source_coverage import docx_coverage


def docx(text):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        archive.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/'
            'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>' + text +
            '</w:t></w:r></w:p></w:body></w:document>')
    return output.getvalue()


class SourceCoverageTests(unittest.TestCase):
    def rendered(self, text):
        return patch('services.template_documents.source_coverage.PdfReader',
            return_value=SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: text)]))

    def test_successful_pdf_container_with_broken_chinese_is_rejected(self):
        original = '春夏秋冬风雨雷电山川湖海天地日月星辰校园阅读写作知识学习' * 10
        with self.rendered('秋' * len(original)):
            with self.assertRaisesRegex(RuntimeError, '正文覆盖'):
                docx_coverage(docx(original), b'not-a-real-pdf')

    def test_minor_unmapped_original_text_is_retained_as_supplement(self):
        original = '阅读材料' * 100 + '学校'
        with self.rendered('阅读材料' * 100):
            result = docx_coverage(docx(original), b'not-a-real-pdf')
        self.assertGreater(result['text_coverage'], .98)
        self.assertEqual(result['supplements'], [(1, original)])

    def test_exact_original_text_needs_no_supplement(self):
        with self.rendered('阅读 123'):
            result = docx_coverage(docx('阅读123'), b'not-a-real-pdf')
        self.assertEqual(result['text_coverage'], 1)
        self.assertEqual(result['supplements'], [])

    def test_external_embedded_media_is_rejected_before_render(self):
        output = io.BytesIO(docx('试卷'))
        with zipfile.ZipFile(output, 'a') as archive:
            archive.writestr('word/_rels/document.xml.rels', '<Relationships><Relationship '
                'TargetMode="External" Type="image" Target="file:///private/canary"/></Relationships>')
        with self.assertRaisesRegex(ValueError, '外部链接资源'):
            _check_docx(output.getvalue())

    def test_system_executable_cannot_grant_whole_home_read_access(self):
        if sys.platform != 'darwin':
            self.assertNotEqual(sys.platform, 'darwin')
            return
        with tempfile.TemporaryDirectory() as directory:
            command = isolated_command(Path('/usr/bin/true'), Path(directory), [])
        profile = command[2]
        self.assertNotIn('(allow file-read* (subpath "/"))', profile)
        self.assertIn('(deny network*)', profile)
        self.assertIn('(deny file-read*', profile)

    def test_native_sandbox_cannot_read_unrelated_home_canary(self):
        if sys.platform != 'darwin':
            self.assertNotEqual(sys.platform, 'darwin')
            return
        runtime = Path(shutil.which('soffice') or '/usr/bin/true')
        with tempfile.TemporaryDirectory(dir=Path.home()) as outside, tempfile.TemporaryDirectory() as work:
            canary = Path(outside) / 'canary.txt'
            canary.write_text('unrelated-private-data')
            command = isolated_command(runtime, Path(work).resolve(), [])
            result = subprocess.run([*command[:-1], '/bin/cat', str(canary)],
                                    capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b'unrelated-private-data', result.stdout)


if __name__ == '__main__':
    unittest.main()
