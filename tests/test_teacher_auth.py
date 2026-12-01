"""Unit and integration tests for web teacher auth and remote local_teacher guard."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from services.api.routes.auth_routes import router as auth_router
from services.api.routes.exam_activity_routes import local_teacher
from services.wechat_auth.store import WeChatAuthStore


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(auth_router)

    @app.get("/v1/workbench/ping", dependencies=[Depends(local_teacher)])
    def _ping(request: Request):
        return {"ok": True, "owner": getattr(request.state, "teacher_owner_id", "local-teacher")}

    return app


class TeacherAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "teacher_auth.sqlite3"
        self.wx_db_path = Path(self._tmp.name) / "wechat_auth.sqlite3"
        self._env = patch.dict(
            os.environ,
            {
                "ZHIJUAN_TEACHER_AUTH_DB": str(self.db_path),
                "ZHIJUAN_WECHAT_AUTH_DB": str(self.wx_db_path),
            },
            clear=False,
        )
        self._env.start()
        self.app = _build_app()

    def tearDown(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    def _remote_client(self) -> TestClient:
        return TestClient(self.app, client=("203.0.113.20", 54321))

    def test_register_login_me_and_logout_lifecycle(self) -> None:
        client = self._remote_client()

        # Unauthenticated remote access is blocked (403)
        self.assertEqual(client.get("/v1/workbench/ping").status_code, 403)
        self.assertEqual(client.get("/v1/auth/me").status_code, 401)

        # Register creates account, sets HttpOnly cookie, never returns password_hash
        reg = client.post(
            "/v1/auth/register",
            json={
                "name": "林老师",
                "identifier": "13800138000",
                "password": "Password123",
                "account_type": "teacher",
                "school_name": "实验中学",
                "stage": "junior",
            },
        )
        self.assertEqual(reg.status_code, 200, reg.text)
        body = reg.json()
        self.assertEqual(body["user"]["name"], "林老师")
        self.assertEqual(body["user"]["credits"], 30)
        self.assertNotIn("password_hash", body["user"])
        self.assertIn("zhijuan_session", client.cookies)
        token = body["access_token"]
        user_id = body["user"]["user_id"]

        # Duplicate registration fails with 409
        dup = client.post(
            "/v1/auth/register",
            json={"name": "重复", "identifier": "13800138000", "password": "Password123"},
        )
        self.assertEqual(dup.status_code, 409)

        # Cookie authenticates remote workbench route and binds teacher_owner_id
        ping = client.get("/v1/workbench/ping")
        self.assertEqual(ping.status_code, 200)
        self.assertEqual(ping.json()["owner"], user_id)

        # Bearer token also authenticates a fresh remote client without cookies
        bearer_client = self._remote_client()
        ping_bearer = bearer_client.get("/v1/workbench/ping", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(ping_bearer.status_code, 200)
        self.assertEqual(ping_bearer.json()["owner"], user_id)

        # Logout revokes session on server and clears cookie
        out = client.post("/v1/auth/logout")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(client.get("/v1/auth/me").status_code, 401)
        self.assertEqual(client.get("/v1/workbench/ping").status_code, 403)
        self.assertEqual(
            bearer_client.get("/v1/workbench/ping", headers={"Authorization": f"Bearer {token}"}).status_code,
            403,
        )

        # Wrong password rejected, correct password issues new session
        bad = client.post("/v1/auth/login", json={"identifier": "13800138000", "password": "WrongPassword"})
        self.assertEqual(bad.status_code, 401)
        ok = client.post("/v1/auth/login", json={"identifier": "13800138000", "password": "Password123"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(client.get("/v1/workbench/ping").status_code, 200)

    def test_forwarded_loopback_requires_auth_and_wechat_token_accepted(self) -> None:
        local = TestClient(self.app, client=("127.0.0.1", 12345))
        # Direct loopback without proxy forwarding works for local dev/tests
        self.assertEqual(local.get("/v1/workbench/ping").status_code, 200)
        # Behind reverse proxy (X-Forwarded-For present), unauthenticated request is rejected
        self.assertEqual(
            local.get("/v1/workbench/ping", headers={"X-Forwarded-For": "203.0.113.99"}).status_code,
            403,
        )
        # WeChat Mini Program Bearer token is also accepted remotely
        wx_user, wx_token, _, _ = WeChatAuthStore(self.wx_db_path).upsert_user_and_create_session(
            openid="openid_test_1", unionid="", session_key="sk_1", nickname="微信张老师",
        )
        remote = self._remote_client()
        resp = remote.get("/v1/workbench/ping", headers={"Authorization": f"Bearer {wx_token}"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["owner"], wx_user["user_id"])


if __name__ == "__main__":
    unittest.main()
