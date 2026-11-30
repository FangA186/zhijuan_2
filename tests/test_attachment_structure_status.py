"""Stored source availability is separate from trusted structure parsing state."""
import unittest
from services.workbench.snapshot import _files


class AttachmentStructureStatusTests(unittest.TestCase):
    def setUp(self):
        self.data = {"session_id": "session", "state": {}, "files": [{
            "id": "source", "kind": "original", "status": "READY",
            "media_type": "image/png", "template_id": "template"}]}
        self.job = {"job_kind": "template_parse", "workbench_session_id": "session",
                    "template_id": "template", "status": "RUNNING"}

    def status(self, job=None):
        return _files(self.data, job)[0]["structure_status"]

    def test_saved_original_is_received_without_structure(self):
        self.assertEqual(self.status(), "RECEIVED")
        self.assertEqual(_files(self.data)[0]["status"], "READY")

    def test_parse_lifecycle_bound_to_source_and_session(self):
        for raw, expected in [("QUEUED", "RECEIVED"), ("RUNNING", "PARSING"),
                              ("RECONCILING", "RECONCILING"), ("FAILED", "FAILED"),
                              ("CANCELLED", "FAILED"), ("COMPLETED", "RECEIVED")]:
            with self.subTest(status=raw):
                self.assertEqual(self.status({**self.job, "status": raw}), expected)
        for changes in [{"template_id": "other"}, {"workbench_session_id": "other"},
                        {"job_kind": "generation"}]:
            self.assertEqual(self.status({**self.job, **changes}), "RECEIVED")

    def test_ready_requires_matching_persisted_structure(self):
        self.data["state"]["structure"] = {"template_id": "old"}
        self.assertEqual(self.status(), "RECEIVED")
        self.data["state"]["structure"]["template_id"] = "template"
        self.assertEqual(self.status({**self.job, "status": "COMPLETED"}), "READY")
        self.assertEqual(self.status(), "READY")
        self.assertEqual(self.status(self.job), "PARSING")
        self.assertEqual(self.status({**self.job, "status": "QUEUED"}), "RECEIVED")
        self.assertEqual(self.status({**self.job, "status": "FAILED"}), "FAILED")


if __name__ == "__main__":
    unittest.main()
