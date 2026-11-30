"""Offline tests for the dsh adapter core (no subprocess, no model, no DB)."""
from __future__ import annotations

import os
import time
import unittest

from services.agent_runtime.contract import AgentRequest
from services.agent_runtime.dsh.adapter import DshAgentAdapter, _scoped
from services.agent_runtime.dsh.prompt import build_content_blocks, build_vision_blocks
from services.agent_runtime.dsh.session_tracker import SessionTurnTracker


def _req(**overrides) -> AgentRequest:
    base = dict(task_ref="t1", provider="custom:totokens", model_id="deepseek-flash",
                role="solver", input_payload={"public_question": {}}, schema_name="blind_solver",
                skill_bundle_hash="", policy_hash="", max_iterations=1, deadline_utc="",
                capability_grant_ref="")
    base.update(overrides)
    return AgentRequest(**base)


class DshAdapterFastPathTests(unittest.TestCase):
    def test_health_and_capabilities(self):
        adapter = DshAgentAdapter()
        self.assertEqual(adapter.health()["agent_framework"], "deepseek_harness")
        self.assertFalse(adapter.capabilities()["per_prompt_cancel"])

    def test_deadline_already_passed_is_timed_out_without_dispatch(self):
        result = DshAgentAdapter().run_stage(_req(deadline_utc="2020-01-01T00:00:00Z"))
        self.assertEqual(result.status, "TIMED_OUT")
        self.assertEqual(result.error_code, "DEADLINE_EXPIRED_BEFORE_ADMISSION")

    def test_legacy_engine_is_rejected(self):
        result = DshAgentAdapter().run_stage(_req(engine="hermes"))
        self.assertEqual(result.status, "FAILED")
        self.assertEqual(result.error_code, "UNSUPPORTED_ENGINE")

    def test_cancel_before_start(self):
        result = DshAgentAdapter().run_stage(_req(), cancellation_requested=lambda: True)
        self.assertEqual(result.status, "CANCELLED")

    def test_solver_is_structural_and_each_dispatch_gets_a_fresh_home(self):
        import tempfile
        adapter = DshAgentAdapter()
        adapter.require_isolated("solver")  # structural isolation, must not raise
        first = adapter._launch(_req(), tempfile.mkdtemp())
        second = adapter._launch(_req(), tempfile.mkdtemp())
        self.assertNotEqual(first.dsh_home, second.dsh_home)
        self.assertTrue(os.path.isdir(first.dsh_home) and os.path.isdir(second.dsh_home))

    def test_scoped_envelope_and_prompt(self):
        scoped = _scoped(_req(), "deepseek-flash")
        self.assertEqual(sorted(scoped.input_payload), ["input", "skill_instructions", "skill_name"])
        self.assertEqual(scoped.engine, "deepseek_harness")
        blocks = build_content_blocks(scoped)
        self.assertEqual(blocks[0]["type"], "text")
        self.assertIn("Role: solver.", blocks[0]["text"])

    def test_vision_blocks_reject_wrong_role(self):
        bad = _req(vision_inputs=({"paragraph_id": "p", "relationship_id": "r", "sha256": "00",
                                   "media_type": "image/png", "data_base64": ""},))
        with self.assertRaises(ValueError):
            build_vision_blocks(bad)


class TurnTrackerTests(unittest.TestCase):
    def test_accumulates_text_and_finish_reason(self):
        tracker = SessionTurnTracker("s1", "t1", lambda _: None)
        tracker.handle("session.event", {"sessionId": "s1", "event": {
            "type": "assistant/message", "data": {"message": {"role": "assistant",
                                                              "content": [{"type": "text", "text": '{"ok": true}'}]}}}})
        tracker.handle("session.event", {"sessionId": "other", "event": {"type": "assistant/message"}})
        self.assertEqual(tracker.final_text(), '{"ok": true}')
        tracker.handle("session.event", {"sessionId": "s1", "event": {
            "type": "turn/end", "data": {"reason": {"kind": "completed"}}}})
        self.assertEqual(tracker.finish_reason, "completed")

    def test_ignores_other_session_events(self):
        tracker = SessionTurnTracker("s1", "t1", lambda _: None)
        tracker.handle("session.event", {"sessionId": "other", "event": {"type": "turn/end",
                                                                         "data": {"reason": {"kind": "completed"}}}})
        self.assertIsNone(tracker.finish_reason)

    def test_collects_camelcase_usage_only_from_text_blocks(self):
        tracker = SessionTurnTracker("s1", "t1", lambda _: None)
        tracker.handle("session.event", {"sessionId": "s1", "event": {
            "type": "assistant/message", "data": {"message": {"content": [
                {"type": "reasoning", "text": "private"}, {"type": "text", "text": "OK"}]},
                "usage": {"inputTokens": 11, "outputTokens": 7, "totalTokens": 18}}}})
        self.assertEqual(tracker.usage, {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18})
        self.assertEqual(tracker.final_text(), "OK")


class WaitCancellationTests(unittest.TestCase):
    class _Client:
        def session_wait(self, ref, timeout):
            return {}

    def test_cancel_without_terminal_is_cancelled(self):
        tracker = SessionTurnTracker("s1", "s1", lambda _: None)
        result = DshAgentAdapter()._wait(self._Client(), tracker, _req(task_ref="s1"),
                                         lambda _: None, lambda: True, time.time() + 30)
        self.assertEqual(result.status, "CANCELLED")
        self.assertEqual(result.error_code, "DSH_CANCELLED")

    def test_adapter_cancel_is_honored_without_callback(self):
        adapter = DshAgentAdapter()
        adapter.cancel("s1")
        tracker = SessionTurnTracker("s1", "s1", lambda _: None)
        result = adapter._wait(self._Client(), tracker, _req(task_ref="s1"),
                               lambda _: None, lambda: False, time.time() + 30)
        self.assertEqual(result.status, "CANCELLED")

    def test_late_terminal_after_cancel_stays_unknown(self):
        tracker = SessionTurnTracker("s1", "s1", lambda _: None)
        tracker.finish_reason = "completed"
        result = DshAgentAdapter()._wait(self._Client(), tracker, _req(task_ref="s1"),
                                         lambda _: None, lambda: True, time.time() + 30)
        self.assertEqual(result.status, "UNKNOWN")
        self.assertEqual(result.error_code, "DSH_STOP_PENDING")


class FenceNormalizationTests(unittest.TestCase):
    def test_strips_one_json_fence_but_leaves_prose_alone(self):
        from services.agent_runtime.validation.text import strip_json_fence
        self.assertEqual(strip_json_fence('```json\n{"ok": true}\n```'), '{"ok": true}')
        self.assertEqual(strip_json_fence('```\n{"ok": true}\n```'), '{"ok": true}')
        self.assertEqual(strip_json_fence('这是自然语言总结'), '这是自然语言总结')


if __name__ == "__main__":
    unittest.main()