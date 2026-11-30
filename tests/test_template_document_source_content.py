"""Image sources are verified by retained private asset identity, not OCR prose."""
import unittest

from services.template_documents.validation import split_result
from tests.test_template_documents import document


class TemplateDocumentSourceContentTests(unittest.TestCase):
    def _image_document(self, block_asset):
        doc = document()
        block = doc["sections"][0]["questions"][0]["blocks"][0]
        block.update(type="image", text=None, asset_id=block_asset)
        doc["assets"].append({"id": "image-1", "filename": "diagram.png", "media_type": "image/png"})
        if block_asset == "other-image":
            doc["assets"].append({"id": "other-image", "filename": "other.png", "media_type": "image/png"})
        return doc

    def test_image_source_accepts_retained_asset_without_repeating_ocr_hint(self):
        result = split_result({"document": self._image_document("image-1"), "answers": [], "unclassified": []},
            {"s1"}, {"asset-1", "image-1"}, [{"source_id": "s1", "asset_id": "asset-1", "page": 1,
                "paragraph_id": "p1", "text": "OCR辅助文本", "kind": "image", "asset_ref": "image-1"}])
        self.assertEqual(result[0]["sections"][0]["questions"][0]["blocks"][0]["asset_id"], "image-1")

    def test_image_source_rejects_wrong_retained_asset(self):
        with self.assertRaisesRegex(ValueError, "原件图像未保留"):
            split_result({"document": self._image_document("other-image"), "answers": [], "unclassified": []},
                {"s1"}, {"asset-1", "image-1", "other-image"}, [{"source_id": "s1", "asset_id": "asset-1",
                    "page": 1, "paragraph_id": "p1", "text": "OCR辅助文本", "kind": "image", "asset_ref": "image-1"}])


if __name__ == "__main__":
    unittest.main()
