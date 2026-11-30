"""Whitelist and binding-seal tests for AI layout repair."""
import json
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from docx import Document
from jsonschema import Draft202012Validator
from tests.test_draft_container_binding import sample
from services.draft_first.canonical_student_word import STRATEGY
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.layout_edit_contract import assert_edits, allowed_edits
from services.draft_first.layout_binding_seal import seal_binding, overlay_content
from services.draft_first.template_inventory import source_elements
from services.draft_first.template_fields import clone_frame, field_values
from services.draft_first.layout_header_format import apply_header_format, SOURCE_ID


class Edits(TestCase):
    def setUp(self):
        self.raw, self.content, self.proposal = sample()
        self.compiled = compile_container_binding(self.raw, self.content, self.proposal)
        self.allowed = allowed_edits(self.content, self.proposal)

    def test_only_known_targets_and_format_keys_are_accepted(self):
        good = {'edits': [{'target': 'node', 'id': 'different-alpha',
                           'format': {'font_size_pt': 12, 'option_layout': 'horizontal'}}]}
        rows = assert_edits(good, self.allowed)
        self.assertEqual(rows[0]['format']['font_size_pt'], 12.0)
        for payload in (
            {'edits': [{'target': 'node', 'id': 'other-task-node', 'format': {'font_size_pt': 12}}]},
            {'edits': [{'target': 'node', 'id': 'different-alpha', 'format': {'text': '改题'}}]},
            {'edits': [{'target': 'node', 'id': 'different-alpha', 'format': {'font_size_pt': 4}}]},
            {'edits': [{'target': 'node', 'id': 'different-alpha', 'format': {}}]},
            {'edits': [{'target': 'node', 'id': 'different-alpha', 'format': {'font_size_pt': True}}]},
            {'edits': [{'target': 'node', 'id': 'different-alpha', 'format': {'font_size_pt': 12}},
                       {'target': 'node', 'id': 'different-alpha', 'format': {'font_size_pt': 13}}]},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                assert_edits(payload, self.allowed)

    def test_seal_changes_binding_hash_and_overlays_only_render_copy(self):
        edits = [{'target': 'node', 'id': 'different-alpha',
                  'format': {'font_size_pt': 12, 'line_spacing': 1.4}}]
        sealed = seal_binding(self.compiled, edits, self.content, self.proposal)
        self.assertNotEqual(sealed['binding_hash'], self.compiled['binding_hash'])
        self.assertEqual(sealed['node_format']['different-alpha']['line_spacing'], 1.4)
        self.assertEqual(sealed['node_format']['different-alpha']['font_size_pt'], 12.0)
        self.assertNotIn('format', self.content['nodes'][0])
        self.assertEqual(overlay_content(self.content, sealed)['nodes'][0]['format']['font_size_pt'], 12.0)

    def test_original_word_uses_teacher_format_and_rejects_legacy_visual_edits(self):
        edit = {'target': 'node', 'id': 'different-alpha', 'format': {'font_size_pt': 10.5}}
        binding = {'strategy': STRATEGY, 'node_format': {'different-alpha': edit['format']},
                   'visual_edits': [edit]}
        contract = allowed_edits(self.content, None, review_only=True)
        with self.assertRaisesRegex(ValueError, '只可报告问题'):
            assert_edits({'edits': [edit]}, contract)
        with self.assertRaisesRegex(ValueError, '只可报告问题'):
            seal_binding(binding, [], self.content, None)
        with self.assertRaisesRegex(ValueError, '只可报告问题'):
            seal_binding({'strategy': STRATEGY}, [edit], self.content, None)
        content = deepcopy(self.content)
        content['nodes'][0]['format'] = {'font_size_pt': 15}
        self.assertEqual(overlay_content(content, binding), content)

    def test_header_edit_is_bound_to_source_header_paragraph(self):
        header = next(entry for entry in self.proposal['source_blocks'] if entry['role'] == 'header')
        paragraph_id = header['fields'][0]['paragraph_id']
        sealed = seal_binding(self.compiled, [{'target': 'header', 'id': paragraph_id,
                                               'format': {'font_size_pt': 15, 'alignment': 'center'}}],
                              self.content, self.proposal)
        self.assertEqual(sealed['header_format'][paragraph_id]['alignment'], 'center')
        document = Document()
        blocks, paragraphs = source_elements(Document(BytesIO(self.raw)))
        block = blocks[header['block_id']]
        content = {**self.content, 'title': '测试卷'}
        frame = clone_frame(block, paragraphs, header['fields'],
                            field_values({'duration_minutes': 120}, content, None, {}, False),
                            document, trace_ids=True)
        apply_header_format(frame, {paragraph_id: {'font_size_pt': 15, 'alignment': 'center'}}, document)
        self.assertFalse(any(node.get(SOURCE_ID) for node in frame.iter()))
        from docx.oxml.ns import qn
        from docx.text.paragraph import Paragraph
        runs = [run for paragraph in frame.iter(qn('w:p'))
                for run in Paragraph(paragraph, document).runs if run.text]
        self.assertTrue(runs)
        self.assertTrue(all(run.font.size.pt == 15 for run in runs))


def _runs(element):
    from docx.text.paragraph import Paragraph
    return Paragraph(element, None).runs


class StateContract(TestCase):
    def test_state_object_matches_published_schema(self):
        from services.draft_first.layout_review_state import build_visual_review
        schema = json.loads(Path('contracts/layout-review-state-v1.schema.json').read_text())
        state = build_visual_review(status='PAUSED', applied_repair_rounds=2,
            issues=[{'page': 2, 'message': '选项仍竖排'}], candidate_sha256='a' * 64,
            content_revision=3, usage={'prompt_tokens': 10, 'completion_tokens': 5,
            'total_tokens': 15, 'runs': 1}, can_continue=True, blocked_reason='可确认继续')
        Draft202012Validator(schema).validate(state)
        bad = deepcopy(state); bad['status'] = 'DONE'
        with self.assertRaises(Exception):
            Draft202012Validator(schema).validate(bad)
