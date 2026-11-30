"""Supplementary uploads append sources only; they never re-parse the reference paper."""
import unittest
from unittest.mock import patch

from services.workbench import supplementary_append as module
from services.workbench.repository import WorkbenchConflict

TEMPLATE = {"id": "t1", "kind": "original", "source_purpose": "template", "status": "READY", "template_id": "tpl"}
SUPPLEMENT = {"id": "s1", "kind": "original", "source_purpose": "supplementary", "status": "READY", "template_id": "tpl"}


_MISSING = object()


def session(files, version=3, structure=_MISSING, **extra):
    state = {"structure": {"version": 1} if structure is _MISSING else structure, **extra}
    return {"session_id": "sess", "version": version, "state": state, "files": files}


class FakeRepo:
    def __init__(self, data):
        self.data = data

    def get(self, session_id):
        return self.data


class ReferenceSelectionTests(unittest.TestCase):
    def test_only_ready_template_counts_as_existing_reference(self):
        self.assertEqual(module._reference_file({"files": [SUPPLEMENT, TEMPLATE]}), TEMPLATE)
        self.assertIsNone(module._reference_file({"files": [SUPPLEMENT]}))
        stale = {**TEMPLATE, "status": "RECEIVED"}
        self.assertIsNone(module._reference_file({"files": [stale]}))

    def test_image_group_needs_teacher_text_and_is_complete(self):
        ref = {"asset_id": "a1", "filename": "范围.png", "sha256": "f" * 64, "media_type": "image/png",
               "storage_key": "tpl/a1.png", "role": "original"}
        group = module._supplementary_group(ref, {"filename": "范围.png"}, text="考查范围：第一单元")
        self.assertTrue(group["complete"])
        self.assertEqual(group["asset_id"], "a1")
        self.assertEqual(len(group["segments"]), 1)
        self.assertEqual(group["segments"][0]["text"], "考查范围：第一单元")
        self.assertEqual(group["segments"][0]["source_id"], "supp-a1-text")
        self.assertTrue(group["segments"][0]["context_only"])

    def test_extracted_group_prefixes_source_ids_and_keeps_extraction_flags(self):
        ref = {"asset_id": "a2", "filename": "补充.docx", "sha256": "e" * 64,
               "media_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
               "storage_key": "tpl/a2.docx", "role": "original"}
        extracted = {"assets": [ref], "pages": [{"page": 1}], "complete": True, "errors": [],
                     "segments": [{"source_id": "p1", "kind": "text", "text": "要求"}]}
        group = module._supplementary_group(ref, {}, extracted=extracted)
        self.assertEqual(group["segments"][0]["source_id"], "supp-a2-p1")
        self.assertEqual(group["preview_pages"], [{"page": 1}])
        self.assertTrue(group["complete"])


class AdmissionTests(unittest.TestCase):
    def test_no_existing_reference_is_rejected_before_any_write(self):
        with patch("services.workbench.repository.WorkbenchRepository",
                   return_value=FakeRepo(session([SUPPLEMENT]))):
            with self.assertRaises(ValueError) as caught:
                module.append_supplementary("sess", 3, [("范围.png", b"x")], "key-1")
        self.assertIn("请先上传参考卷", str(caught.exception))

    def test_structure_not_ready_is_rejected(self):
        with patch("services.workbench.repository.WorkbenchRepository",
                   return_value=FakeRepo(session([TEMPLATE], structure=None))):
            with self.assertRaises(ValueError) as caught:
                module.append_supplementary("sess", 3, [("范围.png", b"x")], "key-2")
        self.assertIn("结构尚未就绪", str(caught.exception))

    def test_version_mismatch_conflicts(self):
        with patch("services.workbench.repository.WorkbenchRepository",
                   return_value=FakeRepo(session([TEMPLATE], version=9))):
            with self.assertRaises(WorkbenchConflict):
                module.append_supplementary("sess", 3, [("范围.png", b"x")], "key-3")

    def test_same_key_with_different_content_conflicts(self):
        digest = module._request_digest("sess", 3, [("a.png", b"x")], "", {})
        with patch("services.workbench.repository.WorkbenchRepository",
                   return_value=FakeRepo(session([TEMPLATE],
                       supplementary_appends={"key-4": {"digest": digest, "asset_ids": ["a1"]}}))):
            with self.assertRaises(ValueError) as caught:
                module.append_supplementary("sess", 3, [("b.png", b"y")], "key-4")
        self.assertIn("Idempotency-Key", str(caught.exception))

    def test_auto_reinterpret_is_skipped_without_a_previous_form(self):
        with patch.object(module, "_last_values", return_value=None):
            self.assertFalse(module._auto_reinterpret("sess", "key-6"))

    def test_replay_returns_snapshot_without_touching_storage(self):
        digest = module._request_digest("sess", 3, [("a.png", b"x")], "", {})
        with patch("services.workbench.repository.WorkbenchRepository",
                   return_value=FakeRepo(session([TEMPLATE],
                       supplementary_appends={"key-5": {"digest": digest, "asset_ids": ["a1"]}}))), \
             patch.object(module.TemplateFileStore, "save", side_effect=AssertionError("must not save")), \
             patch("services.workbench.snapshot.snapshot", return_value={"session_id": "sess"}) as snap:
            self.assertEqual(module.append_supplementary("sess", 3, [("a.png", b"x")], "key-5"),
                             {"session_id": "sess"})
        self.assertTrue(snap.called)


if __name__ == "__main__":
    unittest.main()
