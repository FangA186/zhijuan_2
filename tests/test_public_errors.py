import unittest
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from services.public_errors.fastapi import install_public_error_handlers
from services.public_errors.normalize import normalize_error


class PublicErrorTests(unittest.TestCase):
    def test_status_and_shape_are_stable(self):
        error = normalize_error(code="BAD_INPUT", status=422, message="调整填写内容")
        payload = error.to_dict()["error"]
        self.assertEqual(error.category, "validation")
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["explanation_source"], "fallback")
        self.assertIn("field_errors", payload)
        self.assertEqual(error.retryable, False)

    @patch("services.public_errors.fastapi.explain", side_effect=lambda error: error)
    def test_http_validation_and_unknown_errors_are_wrapped(self, _explain):
        app = FastAPI()
        install_public_error_handlers(app)

        @app.get("/denied")
        def denied():
            raise HTTPException(403, "无权访问")

        @app.get("/item/{item_id}")
        def item(item_id: int):
            return {"id": item_id}

        @app.get("/crash")
        def crash():
            raise RuntimeError("sensitive raw stack marker")

        client = TestClient(app, raise_server_exceptions=False)
        denied = client.get("/denied")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["error"]["category"], "permission")
        invalid = client.get("/item/not-an-int")
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()["error"]["category"], "validation")
        self.assertNotIn("input", str(invalid.json()))
        crash = client.get("/crash")
        self.assertEqual(crash.status_code, 500)
        self.assertNotIn("sensitive raw stack marker", str(crash.json()))

    @patch("services.public_errors.fastapi.explain")
    def test_all_error_handlers_attempt_explanation(self, explain):
        from services.public_errors.models import PublicError
        explain.side_effect = lambda error: error
        app = FastAPI()
        install_public_error_handlers(app)

        @app.get("/bad")
        def bad():
            raise HTTPException(422, "可操作的原始说明")

        client = TestClient(app)
        response = client.get("/bad")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["message"], "可操作的原始说明")
        explain.assert_called_once()


if __name__ == "__main__":
    unittest.main()
