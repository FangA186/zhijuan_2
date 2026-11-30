"""API tests for /v1/workbench/sessions/{session_id}/guidance endpoint."""
from __future__ import annotations

import unittest
from fastapi.testclient import TestClient

from services.api.main import app
from services.workbench.repository import WorkbenchRepository


class GuidanceRoutesTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.repo = WorkbenchRepository()

    def test_guidance_missing_idempotency_key(self):
        response = self.client.post("/v1/workbench/sessions/test-s/guidance", json={
            "target_version": 1, "values": {},
        })
        self.assertEqual(response.status_code, 422)

    def test_guidance_session_not_found(self):
        response = self.client.post("/v1/workbench/sessions/non-existent-session-xyz/guidance",
            headers={"Idempotency-Key": "test-key-1"},
            json={"target_version": 1, "values": {}})
        self.assertEqual(response.status_code, 404)

    def test_guidance_rejects_current_session(self):
        # 'current' is global session, full conversational guidance is for isolated sessions only
        response = self.client.post("/v1/workbench/sessions/current/guidance",
            headers={"Idempotency-Key": "test-key-2"},
            json={"target_version": 1, "values": {}})
        self.assertEqual(response.status_code, 422)

    def test_guidance_version_conflict(self):
        sess_id = self.repo.create("conf-test-key")
        # Target version is 999 which does not match current version 1
        response = self.client.post(f"/v1/workbench/sessions/{sess_id}/guidance",
            headers={"Idempotency-Key": "test-key-3"},
            json={"target_version": 999, "values": {}})
        self.assertEqual(response.status_code, 409)
        self.assertIn("版本已变化", response.json()["detail"])



if __name__ == "__main__":
    unittest.main()
