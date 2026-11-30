"""Fake-only checks for the locked Hermes no-replay build overlay."""
from __future__ import annotations

import ast
import importlib.util
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/hermes-agent"
PATCH_FILE = ROOT / "infra/hermes-solver/apply_gpt_responses_no_replay.py"
SPEC = importlib.util.spec_from_file_location("gpt_no_replay_patch", PATCH_FILE)
PATCH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCH)


def copy_sources(destination: Path) -> None:
    for relative in PATCH.SOURCE_HASHES:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(VENDOR / relative, target)
        os.chmod(target, stat.S_IMODE((VENDOR / relative).stat().st_mode))


def recovery_function(path: Path):
    tree = ast.parse(path.read_text())
    node = next(item for item in tree.body if isinstance(item, ast.FunctionDef)
                and item.name == "try_recover_primary_transport")
    code = compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec")
    namespace = {"env_var_enabled": lambda name: os.getenv(name) == "1"}
    exec(code, namespace)
    return namespace[node.name]


class HermesModelReplayOverlayTests(unittest.TestCase):
    def test_overlay_guards_physical_stream_posts_and_keeps_normal_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            hermes_root = temp_root / "hermes"
            copy_sources(hermes_root)
            original_modes = {relative: stat.S_IMODE((hermes_root / relative).stat().st_mode)
                              for relative in PATCH.SOURCE_HASHES}
            PATCH.apply_patch(hermes_root, PATCH.SOURCE_COMMIT)
            for relative, mode in original_modes.items():
                self.assertEqual(stat.S_IMODE((hermes_root / relative).stat().st_mode), mode)

            overlay_root = temp_root / "overlay"
            overlay_agent = overlay_root / "agent"
            overlay_agent.mkdir(parents=True)
            init_text = 'from pkgutil import extend_path\n__path__ = extend_path(__path__, __name__)\n'
            init_text += f'__path__.append({str(VENDOR / "agent")!r})\n'
            init_text += 'from . import jiter_preload as _jiter_preload\n'
            (overlay_agent / "__init__.py").write_text(init_text)
            for relative in PATCH.SOURCE_HASHES:
                shutil.copyfile(hermes_root / relative, overlay_root / relative)

            fake = r'''
import httpx
import os
import sys, types
openai = types.ModuleType("openai")
openai.APIConnectionError = type("APIConnectionError", (Exception,), {})
sys.modules["openai"] = openai
hermes_cli = types.ModuleType("hermes_cli")
hermes_cli.__path__ = [os.path.join(os.environ["PYTHONPATH"].split(os.pathsep)[1], "hermes_cli")]
providers = types.ModuleType("hermes_cli.providers")
providers.is_actual_route = lambda *_args: False
hermes_cli.providers = providers
sys.modules["hermes_cli"] = hermes_cli
sys.modules["hermes_cli.providers"] = providers
from types import SimpleNamespace
from agent.codex_runtime import run_codex_stream
import agent.codex_runtime as codex_runtime
codex_runtime._stream_drain_timeout = lambda: 0
codex_runtime._prune_zero_event_retry_payload = lambda kwargs, *_args: kwargs

def make_agent():
    return SimpleNamespace(api_mode="codex_responses", provider="custom:totokens",
        model="gpt-5.6-sol", base_url="http://budget-proxy:8650/v1", session_id="",
        _interrupt_requested=False, _last_api_first_chunk_at=None,
        _fire_stream_delta=lambda *_: None, _fire_reasoning_delta=lambda *_: None,
        _touch_activity=lambda *_: None, _client_log_context=lambda: "fake",
        _buffer_diagnostic_status=lambda *_: None)

def failed_create(error):
    calls, errors = [], []
    def create(**_kwargs):
        calls.append(1)
        raise error()
    client = SimpleNamespace(base_url="http://budget-proxy:8650/v1",
                             responses=SimpleNamespace(create=create))
    try:
        run_codex_stream(make_agent(), {"model":"gpt-5.6-sol","instructions":"x","input":"x"},
                         client=client)
    except Exception as exc:
        errors.append(type(exc).__name__ + ":" + str(exc))
    if len(calls) != 1:
        print("fake failure", len(calls), errors)
    return len(calls)

for error in (lambda: httpx.ReadTimeout("lost"), lambda: httpx.ReadError("lost"),
              lambda: httpx.RemoteProtocolError("lost")):
    count = failed_create(error)
    assert count == 1, f"{error.__code__.co_firstlineno}: POST count={count}"

os.environ.pop("ZHIJUAN_DISABLE_MODEL_REPLAY", None)
calls = []
events = [
    SimpleNamespace(type="response.output_text.delta", delta="OK"),
    SimpleNamespace(type="response.completed", response=SimpleNamespace(
        id="resp_fake", status="completed",
        usage=SimpleNamespace(input_tokens=1, output_tokens=1, total_tokens=2))),
]
def create_normal(**_kwargs):
    calls.append(1)
    if len(calls) == 1:
        raise httpx.ReadTimeout("one transient fake")
    return iter(events)
client = SimpleNamespace(base_url="http://budget-proxy:8650/v1",
                         responses=SimpleNamespace(create=create_normal))
result = run_codex_stream(make_agent(), {"model":"gpt-5.6-sol","instructions":"x","input":"x"},
                          client=client)
assert len(calls) == 2 and result.status == "completed" and result.output_text == "OK"

print("physical retry fakes: PASS")
'''
            env = {
                "PATH": os.environ.get("PATH", ""),
                "PYTHONPATH": os.pathsep.join((str(overlay_root), str(VENDOR))),
                "PYTHONNOUSERSITE": "1",
                "ZHIJUAN_DISABLE_MODEL_REPLAY": "1",
            }
            result = subprocess.run([sys.executable, "-c", fake], cwd=temp_root, env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("physical retry fakes: PASS", result.stdout)

            recovery = recovery_function(hermes_root / "agent/agent_runtime_helpers.py")
            with patch_env("ZHIJUAN_DISABLE_MODEL_REPLAY", "1"):
                calls = []
                agent = SimpleRecoveryAgent(calls)
                self.assertFalse(recovery(agent, type("ReadError", (Exception,), {})("lost"),
                                          retry_count=1, max_retries=1))
                self.assertEqual(calls, [])

    def test_source_revision_and_hash_mismatch_fail_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            copy_sources(root)
            with self.assertRaisesRegex(ValueError, "revision"):
                PATCH.apply_patch(root, "wrong")
            changed = root / "agent/codex_runtime.py"
            changed.write_text(changed.read_text() + "\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                PATCH.apply_patch(root, PATCH.SOURCE_COMMIT)


class patch_env:
    def __init__(self, key, value):
        self.key, self.value = key, value

    def __enter__(self):
        self.old = os.environ.get(self.key)
        os.environ[self.key] = self.value

    def __exit__(self, *_args):
        if self.old is None:
            os.environ.pop(self.key, None)
        else:
            os.environ[self.key] = self.old


class SimpleRecoveryAgent:
    api_mode = "codex_responses"
    _fallback_activated = False
    provider = "custom:totokens"

    def __init__(self, calls):
        self.calls = calls

    def _is_openrouter_url(self): self.calls.append("openrouter"); return False
    def _retire_shared_openai_client(self, *_args, **_kwargs): self.calls.append("retire")


if __name__ == "__main__":
    unittest.main()
