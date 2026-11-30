"""Offline unit tests for WeChat Mini Program auth & avatar routes."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from services.api.main import app

_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _mock_response(payload: dict, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    return resp


class WeChatAuthRoutesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._db_path = str(Path(self._tmp.name) / "wechat_auth.sqlite3")
        self._avatar_dir = str(Path(self._tmp.name) / "avatars")
        self._env_patch = patch.dict(
            os.environ,
            {
                "ZHIJUAN_WECHAT_AUTH_DB": self._db_path,
                "ZHIJUAN_WECHAT_AVATAR_DIR": self._avatar_dir,
                "WECHAT_APPID": "wx747e25fcf685893e",
                "WECHAT_APPSECRET": "super-secret-value-never-leak",
            },
        )
        self._env_patch.start()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self._env_patch.stop()
        self._tmp.cleanup()

    def test_missing_credentials_returns_503_without_secret(self) -> None:
        with patch.dict(os.environ, {"WECHAT_APPID": "", "WECHAT_APPSECRET": ""}):
            res = self.client.post("/v1/auth/wechat/login", json={"code": "code-1"})
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["code"], "WECHAT_NOT_CONFIGURED")
        self.assertNotIn("super-secret-value-never-leak", res.text)

    @patch("services.wechat_auth.code2session.httpx.get")
    def test_login_me_patch_avatar_logout_no_session_key_leak(self, mock_get: MagicMock) -> None:
        mock_get.return_value = _mock_response({
            "openid": "openid_teacher_001",
            "unionid": "unionid_teacher_001",
            "session_key": "raw-session-key-must-stay-server-side",
        })

        res1 = self.client.post("/v1/auth/wechat/login", json={"code": "wx-code-1", "nickname": "方老师"})
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.headers.get("cache-control"), "private, no-store")
        body1 = res1.json()
        self.assertTrue(body1["is_new_user"])
        self.assertEqual(body1["user"]["name"], "方老师")
        self.assertNotIn("raw-session-key-must-stay-server-side", res1.text)
        self.assertNotIn("super-secret-value-never-leak", res1.text)
        self.assertNotIn("session_key", body1)
        self.assertNotIn("openid", body1["user"])

        token = body1["access_token"]
        user_id = body1["user"]["user_id"]

        # Repeat login reuses same user_id
        res2 = self.client.post("/v1/auth/wechat/login", json={"code": "wx-code-2"})
        self.assertEqual(res2.status_code, 200)
        self.assertFalse(res2.json()["is_new_user"])
        self.assertEqual(res2.json()["user"]["user_id"], user_id)

        # Unauthenticated /me and /avatar -> 401
        self.assertEqual(self.client.get("/v1/auth/wechat/me").status_code, 401)
        self.assertEqual(
            self.client.post("/v1/auth/wechat/avatar", files={"file": ("a.png", _TINY_PNG, "image/png")}).status_code,
            401,
        )

        # Upload invalid avatar -> 400
        bad_av = self.client.post(
            "/v1/auth/wechat/avatar",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("a.txt", b"not-an-image", "text/plain")},
        )
        self.assertEqual(bad_av.status_code, 400)

        # Upload valid PNG avatar -> 200 and retrievable via GET
        av = self.client.post(
            "/v1/auth/wechat/avatar",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("avatar.png", _TINY_PNG, "image/png")},
        )
        self.assertEqual(av.status_code, 200)
        avatar_url = av.json()["avatar_url"]
        self.assertTrue(avatar_url.startswith(f"/v1/auth/wechat/avatar/{user_id}"))
        got = self.client.get(avatar_url)
        self.assertEqual(got.status_code, 200)
        self.assertEqual(got.content, _TINY_PNG)
        self.assertEqual(got.headers.get("content-type"), "image/png")

        # PATCH /me updates profile
        patched = self.client.patch(
            "/v1/auth/wechat/me",
            headers={"Authorization": f"Bearer {token}"},
            json={"name": "王老师", "school_name": "海淀实验中学", "stage": "senior"},
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["user"]["name"], "王老师")
        self.assertEqual(patched.json()["user"]["school_name"], "海淀实验中学")

        # Logout revokes token -> /me returns 401
        out = self.client.post("/v1/auth/wechat/logout", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(out.status_code, 200)
        self.assertEqual(
            self.client.get("/v1/auth/wechat/me", headers={"Authorization": f"Bearer {token}"}).status_code,
            401,
        )

    @patch("services.wechat_auth.code2session.httpx.get")
    def test_wechat_error_codes_mapped_without_secret_leak(self, mock_get: MagicMock) -> None:
        for errcode, expected_status in [(40029, 400), (40163, 400), (40125, 503)]:
            mock_get.return_value = _mock_response({"errcode": errcode, "errmsg": "bad super-secret-value-never-leak"})
            res = self.client.post("/v1/auth/wechat/login", json={"code": "bad-code"})
            self.assertEqual(res.status_code, expected_status)
            self.assertNotIn("super-secret-value-never-leak", res.text)


if __name__ == "__main__":
    unittest.main()
