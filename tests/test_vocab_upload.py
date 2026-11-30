"""Vocabulary-page upload is intentionally closed; serving keeps local files."""
import base64
import unittest

from fastapi.testclient import TestClient

from services.api.main import app


class TestVocabUploadClosed(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_upload_is_closed_with_actionable_status(self):
        payload = {"filename": "unit1.jpg",
                   "content_base64": base64.b64encode(b"\xff\xd8\xff\xe0fake").decode("utf-8")}
        response = self.client.post("/v1/curriculum/vocab/upload", json=payload)
        self.assertEqual(response.status_code, 410)
        self.assertIn("词表页上传已关闭", response.json()["detail"])

    def test_missing_custom_image_is_404(self):
        self.assertEqual(self.client.get("/v1/curriculum/vocab/custom-images/none.jpg").status_code, 404)

    def test_path_traversal_is_blocked(self):
        response = self.client.get("/v1/curriculum/vocab/custom-images/../../etc/passwd")
        self.assertIn(response.status_code, [400, 404])


if __name__ == "__main__":
    unittest.main()
