"""Tool-file proof and confinement for the layout visual reviewer."""
import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from services.agent_runtime.contract import AgentResult
from services.agent_runtime.dsh.layout_tool_output import collect_layout_edits
from services.draft_first.layout_edit_contract import allowed_edits


def request(allowed):
    return SimpleNamespace(role='layout_visual_reviewer',
                           input_payload={'visual_edit_contract': allowed})


def result():
    return AgentResult('SUCCEEDED', {}, (), {}, None)


class ToolOutput(TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.root = Path(self.workspace.name)
        self.allowed = {'node_ids': ['n1'], 'header_ids': ['h1']}
        self.req = request(self.allowed)

    def tearDown(self):
        self.workspace.cleanup()

    def write(self, payload):
        (self.root / 'layout_edits.json').write_text(json.dumps(payload))

    def test_real_tool_call_and_valid_edits_are_accepted(self):
        self.write({'edits': [{'target': 'node', 'id': 'n1',
                               'format': {'font_size_pt': 11}}]})
        out = collect_layout_edits(result(), self.req, self.root,
                                   [{'name': 'write', 'arguments': {'path': 'layout_edits.json'}}])
        self.assertEqual(out.status, 'SUCCEEDED')
        self.assertEqual(out.payload['tool_edits'][0]['target'], 'node')
        self.assertTrue(out.payload['tool_audit']['layout_file_written'])
        self.assertTrue(out.payload['tool_audit']['workspace_confined'])

    def test_file_without_a_tool_call_is_not_proof(self):
        self.write({'edits': []})
        out = collect_layout_edits(result(), self.req, self.root, [])
        self.assertEqual(out.status, 'FAILED')
        self.assertEqual(out.error_code, 'LAYOUT_TOOL_PROOF_MISSING')

    def test_symlink_or_unknown_target_is_rejected(self):
        outside = Path(tempfile.mkdtemp()) / 'outside.json'
        outside.write_text(json.dumps({'edits': []}))
        os.symlink(outside, self.root / 'layout_edits.json')
        out = collect_layout_edits(result(), self.req, self.root,
                                   [{'name': 'write', 'arguments': {'path': 'layout_edits.json'}}])
        self.assertEqual(out.error_code, 'LAYOUT_TOOL_OUTPUT_INVALID')
        (self.root / 'layout_edits.json').unlink()
        self.write({'edits': [{'target': 'node', 'id': 'other-task',
                               'format': {'font_size_pt': 11}}]})
        out = collect_layout_edits(result(), self.req, self.root,
                                   [{'name': 'bash', 'arguments': {'command': 'cat > layout_edits.json'}}])
        self.assertEqual(out.error_code, 'LAYOUT_TOOL_OUTPUT_INVALID')

    def test_absent_file_is_reported_as_no_edits_not_failure(self):
        out = collect_layout_edits(result(), self.req, self.root, [])
        self.assertEqual(out.status, 'SUCCEEDED')
        self.assertEqual(out.payload['tool_edits'], [])

    def test_original_word_review_cannot_submit_an_edit_file(self):
        req = request({**self.allowed, 'review_only': True})
        clean = collect_layout_edits(result(), req, self.root)
        self.assertEqual(clean.status, 'SUCCEEDED')
        for values in ({'font_size_pt': 11}, {'line_spacing': 1.1}, {'space_after_pt': 3}):
            with self.subTest(values=values):
                self.write({'edits': [{'target': 'node', 'id': 'n1', 'format': values}]})
                out = collect_layout_edits(result(), req, self.root,
                    [{'name': 'write', 'arguments': {'path': 'layout_edits.json'}}])
                self.assertEqual(out.status, 'FAILED')
                self.assertEqual(out.error_code, 'LAYOUT_TOOL_OUTPUT_INVALID')

    def test_non_reviewer_or_failed_result_is_passed_through_untouched(self):
        req = SimpleNamespace(role='draft_author', input_payload={})
        self.assertEqual(collect_layout_edits(result(), req, self.root, []).payload, {})
        bad = AgentResult('FAILED', {}, (), {}, 'X')
        self.assertIs(collect_layout_edits(bad, self.req, self.root, []), bad)
