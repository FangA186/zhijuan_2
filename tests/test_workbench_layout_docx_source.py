import hashlib
import unittest

from services.workbench.reference_layout_docx_source import resolve_source_docx_for_render, resolve_trusted_source_docx
from services.workbench.reference_layout_errors import LayoutRenderError


class Store:
    def __init__(self, data): self.data = data
    def read(self, key): return self.data[key]


class LayoutDocxSourceTests(unittest.TestCase):
    def setUp(self):
        self.data = b"trusted docx bytes"
        digest = hashlib.sha256(self.data).hexdigest()
        self.record = {"template_id": "template", "version": 3, "source_sha256": "a" * 64,
            "layout_hash": "b" * 64, "source_files": [{"asset_id": "asset", "filename": "source.docx",
                "sha256": digest}]}
        self.bundle = {"assets": [{"asset_id": "asset", "role": "original", "sha256": digest,
            "storage_key": "source/private.docx"}]}

    def test_resolver_checks_original_asset_and_single_asset_hash(self):
        result = resolve_trusted_source_docx(self.record, self.bundle, Store({"source/private.docx": self.data}))
        self.assertEqual(result, self.data)
        self.assertEqual(self.record["source_sha256"], "a" * 64)  # aggregate hash is independent

    def test_ambiguous_docx_returns_unsupported_fit_report(self):
        self.record["source_files"].append(dict(self.record["source_files"][0], asset_id="second"))
        with self.assertRaises(LayoutRenderError) as error:
            resolve_source_docx_for_render(self.record)
        self.assertEqual(error.exception.fit_report["status"], "UNSUPPORTED")
        self.assertFalse(error.exception.fit_report["accepted"])


if __name__ == "__main__":
    unittest.main()
