#!/usr/bin/env python3
"""Apply the project-only no-replay overlay to the exact pinned Hermes source."""
from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
from pathlib import Path

SOURCE_COMMIT = "f925b01791fe052e7d55dc975750c0bd985aff91"
SOURCE_HASHES = {
    "agent/codex_runtime.py": "88bbcfb34e4a7ab4aadf50ea6409eb35a5a6a615dd821a322768215864756f30",
    "agent/agent_runtime_helpers.py": "140e1c8d520f207bc66258407199d8c0b1f85f9d77f1cc6a7185936b459eb912",
}
CODEX_ANCHOR = "    max_stream_retries, model = 1, api_kwargs.get(\"model\")\n"
CODEX_REPLACEMENT = (
    "    max_stream_retries, model = _project_responses_retry_limit(agent), api_kwargs.get(\"model\")\n"
)
CODEX_RESULT_ANCHOR = '''        # No terminal frame AND no usable content = truncated / rejected stream.
        if not self.saw_terminal and not output:
            raise RuntimeError("Codex Responses stream did not emit a terminal response")
'''
CODEX_RESULT_REPLACEMENT = '''        # The project relay treats EOF before any provider terminal frame as unknown.
        if getattr(self, "_project_require_terminal", False) and not self.saw_terminal:
            raise RuntimeError("Codex Responses stream did not emit a terminal response")
        # No terminal frame AND no usable content = truncated / rejected stream.
        if not self.saw_terminal and not output:
            raise RuntimeError("Codex Responses stream did not emit a terminal response")
'''
CODEX_RESULT_RETURN_ANCHOR = '''            error=self.terminal_error, service_tier=self.terminal_service_tier)
'''
CODEX_RESULT_RETURN_REPLACEMENT = '''            error=self.terminal_error, service_tier=self.terminal_service_tier,
            _project_saw_terminal=self.saw_terminal,
            _project_saw_response_completed=self.saw_response_completed)
'''
CODEX_FUNCTION_ANCHOR = "def run_codex_stream(agent, api_kwargs: dict, client: Any = None, on_first_delta=None):\n"
CODEX_FUNCTION = '''def _project_responses_retry_limit(agent: Any) -> int:
    """The project relay treats a lost Responses POST as an unknown billed result."""
    if (os.getenv("ZHIJUAN_DISABLE_MODEL_REPLAY") == "1"
            and getattr(agent, "api_mode", None) == "codex_responses"):
        return 0
    return 1


def _project_requires_responses_terminal(agent: Any) -> bool:
    """Require a real terminal frame only in this project's no-replay relay profile."""
    return (os.getenv("ZHIJUAN_DISABLE_MODEL_REPLAY") == "1"
            and getattr(agent, "api_mode", None) == "codex_responses")


'''
CONSUME_SIGNATURE_ANCHOR = "    on_first_delta=None, on_event=None, interrupt_check=None,\n) -> SimpleNamespace:\n"
CONSUME_SIGNATURE_REPLACEMENT = (
    "    on_first_delta=None, on_event=None, interrupt_check=None, require_terminal=False,\n) -> SimpleNamespace:\n"
)
ASSEMBLER_ANCHOR = (
    "    assembler = _CodexResponseAssembler(model=model, on_text_delta=on_text_delta, on_reasoning_delta=on_reasoning_delta,\n"
    "                                        on_commentary_message=on_commentary_message, on_first_delta=on_first_delta)\n"
)
ASSEMBLER_REPLACEMENT = (
    ASSEMBLER_ANCHOR + "    assembler._project_require_terminal = require_terminal\n"
)
FINALIZER_ANCHOR = "finalizer=lambda: _consume_codex_event_stream(list(intercepted_events), model=model),\n"
FINALIZER_REPLACEMENT = (
    "finalizer=lambda: _consume_codex_event_stream(list(intercepted_events), model=model,\n"
    "                        require_terminal=_project_requires_responses_terminal(agent)),\n"
)
CONSUMER_ANCHOR = (
    "                    on_event=_fenced(_on_event), interrupt_check=_interrupt_or_superseded,\n"
)
CONSUMER_REPLACEMENT = (
    "                    on_event=_fenced(_on_event), interrupt_check=_interrupt_or_superseded,\n"
    "                    require_terminal=_project_requires_responses_terminal(agent),\n"
)
RUNTIMEERROR_ANCHOR = '''            except RuntimeError:
                # "No terminal response"; Relay may still hold a finalizer-assembled response.
                if event_stream is not None and event_stream.final_response is not None:
                    return event_stream.final_response
                raise
'''
RUNTIMEERROR_REPLACEMENT = '''            except RuntimeError:
                # The project relay cannot treat Relay's partial finalizer response as completion.
                if (_project_requires_responses_terminal(agent)
                        or event_stream is None or event_stream.final_response is None):
                    raise
                return event_stream.final_response
'''
FINAL_RETURN_ANCHOR = '''            return final
        finally:
'''
FINAL_RETURN_REPLACEMENT = '''            if (_project_requires_responses_terminal(agent)
                    and not getattr(final, "_project_saw_terminal", False)):
                raise RuntimeError("Codex Responses stream did not emit a terminal response")
            return final
        finally:
'''
RECOVERY_ANCHOR = "    error_type = type(api_error).__name__\n"
RECOVERY_GUARD = '''    if (getattr(agent, "api_mode", None) == "codex_responses"
            and env_var_enabled("ZHIJUAN_DISABLE_MODEL_REPLAY")):
        return False
'''


def _replace_once(text: str, anchor: str, replacement: str, name: str) -> str:
    count = text.count(anchor)
    if count != 1:
        raise ValueError(f"{name}: expected one patch anchor, found {count}")
    return text.replace(anchor, replacement, 1)


def apply_patch(root: Path, revision: str) -> None:
    if revision != SOURCE_COMMIT:
        raise ValueError("Hermes source revision does not match the locked commit")
    originals = {}
    for relative, expected_hash in SOURCE_HASHES.items():
        path = root / relative
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise ValueError(f"{relative}: locked source hash mismatch")
        originals[relative] = data.decode("utf-8")

    codex = originals["agent/codex_runtime.py"]
    codex = _replace_once(codex, CODEX_ANCHOR, CODEX_REPLACEMENT, "codex retry limit")
    codex = _replace_once(codex, CODEX_RESULT_ANCHOR, CODEX_RESULT_REPLACEMENT,
                          "codex terminal response requirement")
    codex = _replace_once(codex, CODEX_RESULT_RETURN_ANCHOR, CODEX_RESULT_RETURN_REPLACEMENT,
                          "codex terminal evidence")
    codex = _replace_once(codex, CODEX_FUNCTION_ANCHOR, CODEX_FUNCTION + CODEX_FUNCTION_ANCHOR,
                          "codex retry policy")
    codex = _replace_once(codex, CONSUME_SIGNATURE_ANCHOR, CONSUME_SIGNATURE_REPLACEMENT,
                          "codex consume terminal option")
    codex = _replace_once(codex, ASSEMBLER_ANCHOR, ASSEMBLER_REPLACEMENT,
                          "codex assembler terminal policy")
    codex = _replace_once(codex, FINALIZER_ANCHOR, FINALIZER_REPLACEMENT,
                          "codex finalizer terminal policy")
    codex = _replace_once(codex, CONSUMER_ANCHOR, CONSUMER_REPLACEMENT,
                          "codex consumer terminal policy")
    codex = _replace_once(codex, RUNTIMEERROR_ANCHOR, RUNTIMEERROR_REPLACEMENT,
                          "codex finalizer partial response guard")
    codex = _replace_once(codex, FINAL_RETURN_ANCHOR, FINAL_RETURN_REPLACEMENT,
                          "codex final response terminal guard")
    recovery = originals["agent/agent_runtime_helpers.py"]
    recovery = _replace_once(recovery, RECOVERY_ANCHOR, RECOVERY_GUARD + RECOVERY_ANCHOR,
                             "primary recovery guard")

    for relative, content in (("agent/codex_runtime.py", codex),
                              ("agent/agent_runtime_helpers.py", recovery)):
        path = root / relative
        source_mode = path.stat().st_mode & 0o777
        fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
        try:
            os.fchmod(fd, source_mode)
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                output.write(content)
            os.replace(temp_name, path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Hermes source root")
    parser.add_argument("--revision", required=True, help="revision label supplied by the locked image build")
    args = parser.parse_args()
    try:
        apply_patch(args.root, args.revision)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
