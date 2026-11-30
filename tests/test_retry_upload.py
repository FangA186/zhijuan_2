"""Retry a failed upload from stored bytes so the teacher never re-selects files."""
import unittest
from unittest.mock import patch

from services.workbench import retry_upload as module


class FakeRepo:
    def __init__(self, session): self.session = session
    def get(self, _sid): return self.session


SESSION = {"session_id": "s1", "version": 3, "state": {}}
JOB = {"template_id": "t1", "workbench_text": "要求", "status": "FAILED"}


class RetryUploadTests(unittest.TestCase):
    def test_without_failed_upload_it_reports_cleanly(self):
        with patch("services.workbench.repository.WorkbenchRepository", return_value=FakeRepo(SESSION)), \
             patch.object(module, "_failed_uploads", return_value=[]):
            with self.assertRaises(ValueError) as caught:
                module.retry_failed_upload("s1", "k1")
        self.assertIn("没有可重试的失败上传", str(caught.exception))

    def test_missing_original_bytes_asks_for_a_new_upload(self):
        with patch("services.workbench.repository.WorkbenchRepository", return_value=FakeRepo(SESSION)), \
             patch.object(module, "_failed_uploads", return_value=[JOB]), \
             patch.object(module, "_stored_files", return_value=[]):
            with self.assertRaises(ValueError) as caught:
                module.retry_failed_upload("s1", "k2")
        self.assertIn("重新上传", str(caught.exception))

    def test_retry_reuses_stored_bytes_and_marks_reference_index(self):
        files = [("补充.docx", b"d", "supplementary"), ("参考卷.pdf", b"p", "template")]
        with patch("services.workbench.repository.WorkbenchRepository", return_value=FakeRepo(SESSION)), \
             patch.object(module, "_failed_uploads", return_value=[JOB]), \
             patch.object(module, "_stored_files", return_value=files), \
             patch.object(module, "upload_structure", return_value={"job_id": "j"}) as upload, \
             patch.object(module, "_drop_failed_template") as drop, \
             patch("services.workbench.snapshot.snapshot", return_value={"session_id": "s1"}) as snap:
            self.assertEqual(module.retry_failed_upload("s1", "k3"), {"session_id": "s1"})
        upload.assert_called_once_with("s1", 3, [("补充.docx", b"d"), ("参考卷.pdf", b"p")], "retry:k3",
                                       "要求", structure_upload_indexes=[1])
        drop.assert_called_once_with("t1")
        snap.assert_called_once_with("s1")


if __name__ == "__main__":
    unittest.main()
