"""Existing workbench blank registrations are readable through the fenced store."""
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from services.template_search.service import TemplateService
from services.template_search.storage import TemplateFileStore


class _Records:
    def __init__(self, files):
        self.files = files

    @staticmethod
    def read_asset(template_id, asset_id):
        return None


class _Jobs:
    pass


class BlankAssetReadTests(unittest.TestCase):
    def test_registered_blank_reads_and_wrong_template_is_rejected(self):
        template_id = str(uuid4())
        with tempfile.TemporaryDirectory() as root:
            files = TemplateFileStore(root)
            saved = files.save(template_id, "空白模板.pdf", b"%PDF-1.4\nblank")
            record = {
                "id": saved["asset_id"], "kind": "blank", "name": saved["filename"],
                "version": 1, "status": "READY", "media_type": saved["media_type"],
                "template_id": template_id,
            }
            registrations = {saved["asset_id"]: record}

            class FakeWorkbench:
                def __init__(self, jobs=None):
                    pass

                def get_file_registration(self, file_id):
                    return registrations.get(file_id)

            repo, records = type("Repo", (), {"jobs": _Jobs()})(), _Records(files)
            with patch.object(TemplateService, "_parts", return_value=(repo, records)), \
                    patch("services.workbench.repository.WorkbenchRepository", FakeWorkbench):
                ref, content = TemplateService.read_asset(template_id, saved["asset_id"])
                self.assertEqual(content, b"%PDF-1.4\nblank")
                self.assertEqual(ref["kind"], "blank")
                self.assertIsNone(TemplateService.read_asset(str(uuid4()), saved["asset_id"]))

    def test_registered_nonblank_or_unknown_media_is_rejected(self):
        template_id, asset_id = str(uuid4()), str(uuid4())
        record = {"id": asset_id, "template_id": template_id, "kind": "original",
                  "status": "READY", "media_type": "application/pdf", "name": "source.pdf"}
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(TemplateService._read_registered_blank(
                template_id, asset_id, record, TemplateFileStore(root)))


if __name__ == "__main__":
    unittest.main()
