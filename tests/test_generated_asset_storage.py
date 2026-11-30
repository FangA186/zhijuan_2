import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from services.template_search.storage import TemplateFileStore
from services.template_search.service import TemplateService


class GeneratedAssetStorageTests(unittest.TestCase):
    def test_deterministic_file_retry_is_idempotent_and_registration_is_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TemplateFileStore(directory)
            template_id, asset_id = str(uuid4()), str(uuid4())
            data = b"%PDF-1.4 synthetic"
            first = store.save(template_id, "student.pdf", data, "application/pdf", asset_id=asset_id)
            second = store.save(template_id, "student.pdf", data, "application/pdf", asset_id=asset_id)
            self.assertEqual(first["storage_key"], second["storage_key"])
            self.assertEqual(store.read(first["storage_key"]), data)
            with self.assertRaises(FileExistsError):
                store.save(template_id, "student.pdf", b"%PDF-1.5 changed", "application/pdf", asset_id=asset_id)
            store.save(template_id, "student.pdf", b"%PDF-1.5 changed", "application/pdf",
                asset_id=asset_id, replace_existing=True)
            final_content = b"%PDF-1.5 changed"
            self.assertEqual(store.read(first["storage_key"]), final_content)
            record = {"id": asset_id, "template_id": template_id, "job_id": template_id,
                "kind": "generated", "status": "READY", "media_type": "application/pdf",
                "name": "student.pdf", "audience": "student"}
            resolved, content = TemplateService._read_registered_asset(template_id, asset_id, record, store)
            self.assertEqual(content, final_content)
            self.assertEqual(resolved["storage_key"], first["storage_key"])
            self.assertIsNone(TemplateService._read_registered_asset(str(uuid4()), asset_id, record, store))
            self.assertIsNone(TemplateService._read_registered_asset(template_id, asset_id,
                {**record, "audience": "private"}, store))


if __name__ == "__main__": unittest.main()
