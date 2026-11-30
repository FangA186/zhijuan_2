"""Real dsh SDK transport smoke: initialize + working-directory/get + shutdown.

This exercises the wire protocol against the actual `dsh --profile sdk` runtime
without a model turn, so it bills nothing. It self-skips when no dsh binary is
installed (CI or a bare checkout).
"""
from __future__ import annotations

import os
import tempfile
import unittest

from services.agent_runtime.dsh.client import DshJsonRpcClient, DshRuntimeError

DSH = os.getenv("ZHIJUAN_DSH_BIN") or (
    "/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh")


@unittest.skipUnless(os.path.isfile(DSH), "dsh runtime not installed")
class DshSdkTransportTests(unittest.TestCase):
    def make_client(self):
        home = tempfile.mkdtemp(prefix="dsh-it-home-")
        workspace = tempfile.mkdtemp(prefix="dsh-it-ws-")
        return DshJsonRpcClient(home, cwd=workspace, dsh_bin=DSH), workspace

    def test_initialize_working_directory_and_shutdown(self):
        client, workspace = self.make_client()
        try:
            client.start()
            info = client.initialize()
            self.assertEqual(info["serverInfo"]["name"], "deepseek-harness-sdk-runtime")
            # Unknown session is created for directory reads without a model turn.
            self.assertEqual(client.working_directory_get("it-no-model")["cwd"], workspace)
        finally:
            client.shutdown()

    def test_resume_missing_session_rejects_without_replacement(self):
        client, _ = self.make_client()
        try:
            client.start()
            client.initialize()
            with self.assertRaises(DshRuntimeError):
                client.session_resume("it-missing-session")
        finally:
            client.shutdown()


if __name__ == "__main__":
    unittest.main()