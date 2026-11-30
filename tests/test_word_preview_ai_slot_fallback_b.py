"""Tests for Option B on-demand AI slot recognition, fingerprint caching, and route wiring."""
from io import BytesIO
import os
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch

from docx import Document
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.agent_runtime.contract import AgentResult
from services.api.routes.workbench_draft_word_preview_route import router as preview_router
from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
from services.draft_first.word_inplace.preview_v2.ai_slot_fallback import (
    SLOT_MAPPER_INSTRUCTIONS, default_dsh_slot_mapper,
)
from services.draft_first.word_inplace.preview_v2.markers import PreviewLayoutError
from services.draft_first.word_inplace.preview_v2.slot_cache import recognize_and_cache_slots
from tools.replay_fault_fixtures import nonstandard_music_template


class WordPreviewAiSlotFallbackOptionBTests(TestCase):
    def test_on_demand_recognition_caches_by_fingerprint_and_enables_zero_cost_preview(self):
        source, content, spec = nonstandard_music_template()
        mapping = {
            'header_end_index': 3,
            'frame_start_index': 8,
            'heading_indices': [3],
            'question_start_indices': [4, 6],
        }
        mapper = Mock(return_value=mapping)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(os.environ, {'ZHIJUAN_TEMPLATE_STORE_DIR': tmp, 'ZHIJUAN_AI_SLOT_FALLBACK': '0'}):
            with self.assertRaises(PreviewLayoutError):
                preview_inplace_word(source, content, spec)
            first = recognize_and_cache_slots(source, content, slot_mapper=mapper, root=tmp)
            self.assertFalse(first['cached'])
            self.assertEqual(mapper.call_count, 1)
            second = recognize_and_cache_slots(source, content, root=tmp)
            self.assertTrue(second['cached'])
            self.assertEqual(second['fingerprint'], first['fingerprint'])
            with patch('services.draft_first.word_inplace.preview_v2.slot_cache.TemplateFileStore') as store_cls:
                store_cls.return_value.root = type(store_cls.return_value.root) if False else __import__('pathlib').Path(tmp)
                out = preview_inplace_word(source, content, spec)
            doc = Document(BytesIO(out['docx']))
            text = '\n'.join(p.text for p in doc.paragraphs)
            self.assertIn('采茶舞曲', text)
            self.assertNotIn('茉莉花', text)

    def test_default_dsh_slot_mapper_sends_dedicated_non_conflicting_instructions(self):
        mock_adapter = Mock()
        mock_adapter.run_stage.return_value = AgentResult(
            status='SUCCEEDED',
            payload={'header_end_index': 3, 'frame_start_index': 8, 'heading_indices': [3], 'question_start_indices': [4, 6]},
            provider_request_ids=(), usage={}, error_code=None,
        )
        with patch('services.agent_runtime.dsh.adapter.DshAgentAdapter', return_value=mock_adapter):
            result = default_dsh_slot_mapper({'phase': 'preview_slot_mapping', 'blocks': []})
        self.assertEqual(result['header_end_index'], 3)
        req = mock_adapter.run_stage.call_args[0][0]
        self.assertEqual(req.schema_name, 'preview-slot-mapping-v1')
        self.assertEqual(req.input_payload.get('skill_instructions'), SLOT_MAPPER_INSTRUCTIONS)
        self.assertNotIn('DraftContainerBindingV1', req.input_payload.get('skill_instructions', ''))

    def test_preview_route_emits_unrecognized_code_and_recognize_endpoint_requires_auth(self):
        app = FastAPI()
        app.include_router(preview_router, prefix='/v1/workbench')
        client = TestClient(app)
        with patch('services.api.routes.workbench_draft_word_preview_route.DraftRepository'), \
             patch('services.api.routes.workbench_draft_word_preview_route.draft_word_preview',
                   side_effect=PreviewLayoutError('原模板只定位到 0 道题，无法安全原位预览')):
            resp = client.get('/v1/workbench/sessions/s1/draft-word-preview?content_revision=1')
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()['error']['code'], 'TEMPLATE_LAYOUT_UNRECOGNIZED')

        with patch('services.api.routes.workbench_draft_word_preview_route.DraftRepository'):
            bad = client.post('/v1/workbench/sessions/s1/draft-word-preview/recognize-slots',
                              json={'content_revision': 1, 'authorize_model': False})
        self.assertEqual(bad.status_code, 400)

        with patch('services.api.routes.workbench_draft_word_preview_route.DraftRepository'), \
             patch('services.api.routes.workbench_draft_word_preview_route.recognize_word_preview_slots',
                   return_value={'ok': True, 'cached': False, 'heading_count': 1, 'question_count': 2}):
            ok = client.post('/v1/workbench/sessions/s1/draft-word-preview/recognize-slots',
                             json={'content_revision': 1, 'authorize_model': True})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()['ok'])
