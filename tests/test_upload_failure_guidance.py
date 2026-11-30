"""An accepted source remains uploaded when preprocessing fails."""
import unittest
from services.workbench.guidance import derive_session_guidance


class UploadFailureGuidanceTests(unittest.TestCase):
    def test_saved_upload_lifecycle_never_reverts_to_upload_prompt(self):
        data = {"session_id": "session", "files": [{"kind": "original"}], "state": {}}
        for status, stage, label in [
            ("FAILED", "blocked", "参考卷解析失败 · 待修复"),
            ("CANCELLED", "blocked", "参考卷解析失败 · 待修复"),
            ("QUEUED", "parsing", "参考卷解析中"),
            ("RUNNING", "parsing", "参考卷解析中"),
            ("RECONCILING", "parsing", "参考卷解析结果待核对"),
            ("COMPLETED", "parsing", "参考卷已接收 · 待结构提取"),
        ]:
            with self.subTest(status=status):
                result = derive_session_guidance(data, None, {"status": status, "stage": "preprocessing"}, None)
                self.assertEqual((result["stage"], result["status_label"]), (stage, label))
                if stage == "blocked": self.assertIn("原卷已保存", result["blocking_reasons"][-1])

    def test_no_original_still_has_no_guidance(self):
        self.assertIsNone(derive_session_guidance({"state": {}, "files": []}, None, None, None))
