"""OCR failure propagation and child-process credential minimization; no native calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import vocab_ocr


class NativeOCRTests(unittest.TestCase):
    def test_unsupported_platform_fails_without_invoking_compiler(self):
        with patch.object(vocab_ocr.sys, 'platform', 'linux'), \
                patch.object(vocab_ocr.shutil, 'which') as which:
            with self.assertRaisesRegex(RuntimeError, 'macOS Vision'):
                vocab_ocr._binary()
            which.assert_not_called()

    def test_source_hash_binary_is_compiled_once_and_reused(self):
        with TemporaryDirectory() as directory:
            binary = Path(directory) / 'mac_vision_ocr-test'

            def compile_to_fixture(args, **kwargs):
                Path(args[-1]).write_bytes(b'compiled fixture')
                return SimpleNamespace(returncode=0)

            with patch.object(vocab_ocr.sys, 'platform', 'darwin'), \
                    patch.object(vocab_ocr, 'OCR_BIN', binary), \
                    patch.object(vocab_ocr.shutil, 'which', return_value='/usr/bin/xcrun'), \
                    patch.object(vocab_ocr.subprocess, 'run', side_effect=compile_to_fixture) as run:
                self.assertEqual(vocab_ocr._binary(), binary)
                self.assertEqual(vocab_ocr._binary(), binary)
                run.assert_called_once()
                self.assertEqual(run.call_args.kwargs['timeout'], 90)
                self.assertLessEqual(set(run.call_args.kwargs['env']), {'PATH', 'HOME', 'TMPDIR'})

    def test_missing_xcrun_fails_explicitly(self):
        with TemporaryDirectory() as directory, \
                patch.object(vocab_ocr.sys, 'platform', 'darwin'), \
                patch.object(vocab_ocr, 'OCR_BIN', Path(directory) / 'ocr'), \
                patch.object(vocab_ocr.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, '命令行开发工具'):
                vocab_ocr._binary()

    def test_ocr_uses_bounded_process_without_provider_credentials(self):
        with patch.object(vocab_ocr, '_binary', return_value=Path('/fixture/ocr')) as binary, \
                patch.object(vocab_ocr.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout='中文题干')) as run:
            self.assertEqual(vocab_ocr.run_ocr(__file__), '中文题干')
            self.assertEqual(run.call_args.kwargs['timeout'], 45)
            self.assertLessEqual(set(run.call_args.kwargs['env']), {'PATH', 'HOME', 'TMPDIR'})
        binary.assert_called_once_with(90)

    def test_request_deadline_can_tighten_compile_and_ocr_timeouts(self):
        with patch.object(vocab_ocr, '_binary', return_value=Path('/fixture/ocr')) as binary, \
                patch.object(vocab_ocr.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout='scan text')) as run:
            self.assertEqual(vocab_ocr.run_ocr(__file__, timeout_seconds=8, compile_timeout_seconds=3), 'scan text')
        self.assertEqual(run.call_args.kwargs['timeout'], 8)
        binary.assert_called_once_with(3)

    def test_nonzero_exit_does_not_masquerade_as_recognized_text(self):
        with patch.object(vocab_ocr, '_binary', return_value=Path('/fixture/ocr')), \
                patch.object(vocab_ocr.subprocess, 'run', return_value=SimpleNamespace(returncode=1, stdout='partial')):
            with self.assertRaisesRegex(RuntimeError, '识别失败'):
                vocab_ocr.run_ocr(__file__)


if __name__ == '__main__':
    unittest.main()
