"""Offline tests for dsh session log, material staging, and role coverage."""
from __future__ import annotations

import os
import unittest

from services.agent_runtime.contract import AgentRequest
from services.agent_runtime.dsh.adapter import _scoped
from services.agent_runtime.dsh.materials import stage_materials
from services.agent_runtime.dsh.prompt import build_content_blocks
from services.agent_runtime.dsh.session_log import append_event, read_terminal, task_log_path
from services.agent_runtime.skills import ROLE_SKILL

ENABLED_ROLES = [role for role in ROLE_SKILL if role != "template_search"]


def _req(**overrides) -> AgentRequest:
    base = dict(task_ref="t1", provider="custom:totokens", model_id="deepseek-flash",
                role="solver", input_payload={"public_question": {}}, schema_name="blind_solver",
                skill_bundle_hash="", policy_hash="", max_iterations=1, deadline_utc="",
                capability_grant_ref="")
    base.update(overrides)
    return AgentRequest(**base)


class SessionLogTests(unittest.TestCase):
    def _write(self, events):
        import tempfile
        directory = tempfile.mkdtemp()
        path = os.path.join(directory, "events.jsonl")
        for event in events:
            append_event(path, event)
        return path

    def test_completed_event_log_reconciles(self):
        # Real dsh shape: usage is camelCase on assistant/message; reasoning excluded.
        path = self._write([
            {"type": "assistant/message", "data": {"turn": 1, "step": 1,
             "message": {"role": "assistant", "content": [
                 {"type": "reasoning", "text": "private"},
                 {"type": "text", "text": '{"ok": true}'}]},
             "usage": {"inputTokens": 3, "outputTokens": 2, "totalTokens": 5}}},
            {"type": "turn/end", "data": {"reason": {"kind": "completed"}}},
        ])
        native = read_terminal(path, "session-1")
        self.assertEqual(native["run_id"], "session-1")
        self.assertEqual(native["status"], "completed")
        self.assertTrue(native["completed"])
        self.assertEqual(native["output"], '{"ok": true}')
        self.assertEqual(native["usage"], {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5})

    def test_truncated_and_cancelled_are_not_completed(self):
        for kind, status in (("max-tokens", "failed"), ("cancelled", "cancelled")):
            with self.subTest(kind=kind):
                path = self._write([{"type": "turn/end", "data": {"reason": {"kind": kind}}}])
                self.assertEqual(read_terminal(path, "s")["status"], status)
                self.assertFalse(read_terminal(path, "s")["completed"])

    def test_no_terminal_or_missing_file_is_unknown(self):
        path = self._write([{"type": "assistant/message", "data": {"message": {"content": []}}}])
        self.assertIsNone(read_terminal(path, "s"))
        self.assertIsNone(read_terminal(path + ".missing", "s"))

    def test_task_log_path_sanitizes_reference(self):
        path = task_log_path("/tmp/state", "run/../evil")
        segment = path.split("/tmp/state/")[1].split("/")[0]
        self.assertNotIn("/", segment)
        import os.path as _p
        self.assertTrue(_p.normpath(path).startswith("/tmp/state/"))


class MaterialStagingTests(unittest.TestCase):
    def test_stages_read_only_and_rejects_escape_or_missing(self):
        import tempfile
        root = tempfile.mkdtemp()
        workspace = tempfile.mkdtemp()
        source = os.path.join(root, "paper.txt")
        with open(source, "w", encoding="utf-8") as handle:
            handle.write("original")
        staged = stage_materials(workspace, ("paper.txt",), root)
        self.assertEqual(staged, ["materials/paper.txt"])
        dest = os.path.join(workspace, "materials", "paper.txt")
        self.assertFalse(os.stat(dest).st_mode & 0o222)
        with self.assertRaises(ValueError):
            stage_materials(workspace, ("../outside.txt",), root)
        with self.assertRaises(ValueError):
            stage_materials(workspace, ("missing.txt",), root)

    def test_prompt_lists_authorized_materials_only_as_paths(self):
        blocks = build_content_blocks(_scoped(_req(), "deepseek-flash"), ("materials/paper.txt",))
        self.assertIn("Authorized materials", blocks[0]["text"])
        self.assertIn("materials/paper.txt", blocks[0]["text"])


class RoleCoverageTests(unittest.TestCase):
    def test_every_enabled_role_scopes_and_builds_a_prompt(self):
        self.assertEqual(len(ENABLED_ROLES), 29)
        self.assertIn("layout_visual_reviewer", ENABLED_ROLES)
        self.assertIn("word_layout_editor", ENABLED_ROLES)
        self.assertTrue({"material_understanding", "error_explainer"} <= set(ENABLED_ROLES))
        self.assertTrue({'draft_author', 'paper_editor', 'scoring_planner', 'paper_reviewer',
                         'draft_layout_mapper', 'answer_author'} <= set(ENABLED_ROLES))
        self.assertIn('scope_prefill', ENABLED_ROLES)
        self.assertIn('listening_material', ENABLED_ROLES)
        for role in ENABLED_ROLES:
            with self.subTest(role=role):
                scoped = _scoped(_req(role=role, input_payload={"sample": 1}, schema_name="s"),
                                 "deepseek-flash")
                self.assertEqual(scoped.input_payload["skill_name"], ROLE_SKILL[role])
                blocks = build_content_blocks(scoped)
                self.assertEqual(blocks[0]["type"], "text")
                self.assertIn(f"Role: {role}.", blocks[0]["text"])
                self.assertIn("Return one JSON object matching s.", blocks[0]["text"])


if __name__ == "__main__":
    unittest.main()
