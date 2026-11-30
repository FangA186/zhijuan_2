"""Scope the project explicit-terminal rule to the audited no-replay runtime."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.test_hermes_model_replay_overlay import PATCH, VENDOR, copy_sources


class HermesTerminalOverlayTests(unittest.TestCase):
    def test_partial_eof_is_unknown_and_typed_terminals_remain_distinct(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "hermes"
            copy_sources(root)
            PATCH.apply_patch(root, PATCH.SOURCE_COMMIT)
            overlay = Path(temp) / "overlay"
            package = overlay / "agent"
            package.mkdir(parents=True)
            init = ('from pkgutil import extend_path\n__path__ = extend_path(__path__, __name__)\n'
                    f'__path__.append({str(VENDOR / "agent")!r})\n'
                    'from . import jiter_preload as _jiter_preload\n')
            (package / "__init__.py").write_text(init)
            (overlay / "agent/codex_runtime.py").write_text((root / "agent/codex_runtime.py").read_text())
            script = r'''
import os, sys, types
from types import SimpleNamespace
openai = types.ModuleType("openai")
openai.APIConnectionError = type("APIConnectionError", (Exception,), {})
sys.modules["openai"] = openai
cli = types.ModuleType("hermes_cli")
cli.__path__ = [os.path.join(os.environ["PYTHONPATH"].split(os.pathsep)[1], "hermes_cli")]
providers = types.ModuleType("hermes_cli.providers")
providers.is_actual_route = lambda *_: False
cli.providers = providers
sys.modules["hermes_cli"] = cli
sys.modules["hermes_cli.providers"] = providers
from agent.codex_runtime import run_codex_stream, _consume_codex_event_stream
import agent.codex_runtime as runtime
runtime._stream_drain_timeout = lambda: 0
runtime._prune_zero_event_retry_payload = lambda kwargs, *_: kwargs
def agent():
    return SimpleNamespace(api_mode="codex_responses", provider="custom:totokens",
        model="gpt-5.6-sol", base_url="http://budget-proxy:8650/v1", session_id="",
        _interrupt_requested=False, _last_api_first_chunk_at=None,
        _fire_stream_delta=lambda *_: None, _fire_reasoning_delta=lambda *_: None,
        _touch_activity=lambda *_: None, _client_log_context=lambda: "fake",
        _buffer_diagnostic_status=lambda *_: None)
calls = []
def partial(**_):
    calls.append(1)
    return iter([SimpleNamespace(type="response.output_text.delta", delta='{"title":"cut')])
client = SimpleNamespace(base_url="http://budget-proxy:8650/v1",
                         responses=SimpleNamespace(create=partial))
os.environ["ZHIJUAN_DISABLE_MODEL_REPLAY"] = "1"
try:
    run_codex_stream(agent(), {"model":"gpt-5.6-sol", "instructions":"x", "input":"x"}, client=client)
    raise AssertionError("EOF partial text must not be returned as complete")
except RuntimeError as exc:
    assert "terminal response" in str(exc)
assert len(calls) == 1
for kind, status in (("response.incomplete", "incomplete"), ("response.failed", "failed")):
    final = _consume_codex_event_stream(iter([SimpleNamespace(type=kind,
        response=SimpleNamespace(status=status))]), model="fake", require_terminal=True)
    assert final.status == status
os.environ.pop("ZHIJUAN_DISABLE_MODEL_REPLAY", None)
final = run_codex_stream(agent(), {"model":"gpt-5.6-sol", "instructions":"x", "input":"x"}, client=client)
assert final.status == "completed"
print("terminal guard fakes: PASS")
'''
            env = {"PATH": os.environ.get("PATH", ""),
                "PYTHONPATH": os.pathsep.join((str(overlay), str(VENDOR))),
                "PYTHONNOUSERSITE": "1", "ZHIJUAN_DISABLE_MODEL_REPLAY": "1"}
            result = subprocess.run([sys.executable, "-c", script], cwd=temp, env=env,
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("terminal guard fakes: PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
