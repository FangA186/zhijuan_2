"""Complete student details remain public, including verified image bytes only."""
import copy
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from services.api.job_run_events import append_activity
from services.workbench.generation_display import generation_display_fields, _verified_asset_preview
from tests.test_student_generation import PUBLIC


class GenerationDetailsTests(unittest.TestCase):
    def setUp(self):
        _verified_asset_preview.cache_clear()

    def display(self, public, **extra):
        job = {'job_id': 'j', 'status': 'COMPLETED', 'generation_mode': 'student_only',
            'spec_snapshot': {'generation_mode': 'student_only'},
            'slots': [{'slot_id': 's1', 'kind': public['kind'], 'status': 'REVIEW_REQUIRED'}]}
        repo = Mock()
        repo.results.return_value = [{'slot_id': 's1', 'candidate': {'public': public, **extra}}]
        return generation_display_fields(job, repo)['generation_display']['completed']

    def test_long_question_and_options_are_complete_while_summary_stays_short(self):
        public = copy.deepcopy(PUBLIC)
        public.update(kind='single_choice', prompt=[{'type': 'text', 'text': '长题干' * 400}],
            options=[{'id': key, 'content': [{'type': 'text', 'text': key + '完整选项'}]}
                     for key in 'ABCD'])
        item = self.display(public)[0]
        self.assertLessEqual(len(item['excerpt']), 600)
        self.assertEqual(item['question'], public)
        self.assertEqual(item['question']['options'][3]['content'][0]['text'], 'D完整选项')
        self.assertEqual(item['context'], [])

    def test_nested_shared_material_follows_leaf_without_sibling_content(self):
        leaf = copy.deepcopy(PUBLIC)
        sibling = {**copy.deepcopy(PUBLIC), 'local_id': 'q02', 'order': 2}
        inner = {**copy.deepcopy(PUBLIC), 'local_id': 'inner', 'kind': 'material_group',
            'prompt': [{'type': 'text', 'text': '内层材料'}], 'score_x100': 0,
            'children': [leaf, sibling]}
        outer = {**copy.deepcopy(PUBLIC), 'local_id': 'outer', 'kind': 'material_group',
            'prompt': [{'type': 'text', 'text': '完整公共材料'}], 'score_x100': 0,
            'children': [inner]}
        items = self.display(outer)
        self.assertEqual(len(items), 2)
        self.assertEqual([q['prompt'][0]['text'] for q in items[0]['context']],
                         ['完整公共材料', '内层材料'])
        self.assertTrue(all(q['children'] == [] for q in items[0]['context']))
        self.assertEqual(items[0]['question'], leaf)

    def test_private_contamination_is_rejected_rather_than_stripped(self):
        self.assertEqual(self.display(copy.deepcopy(PUBLIC), private={'answers': ['SECRET']}), [])
        public = {**copy.deepcopy(PUBLIC), 'reasoning': 'SECRET'}
        self.assertEqual(self.display(public), [])

    def test_only_verified_referenced_public_png_or_svg_is_embedded(self):
        public = {**copy.deepcopy(PUBLIC), 'prompt': [{'type': 'asset',
            'asset_id': 'a' * 64, 'alt': '公开图'}]}
        with patch('services.workbench.generation_display.diagram_asset_matches', return_value=True) as check, \
             patch('services.workbench.generation_display.load_diagram', return_value=b'\x89PNG\r\n\x1a\nimage'):
            item = self.display(public)[0]
        check.assert_called_once_with('a' * 64, '公开图')
        self.assertTrue(item['public_asset_previews']['a' * 64].startswith('data:image/png;base64,'))
        for verified, payload in [(False, b'\x89PNG\r\n\x1a\nimage'), (True, b'<html>private</html>')]:
            _verified_asset_preview.cache_clear()
            with patch('services.workbench.generation_display.diagram_asset_matches', return_value=verified), \
                 patch('services.workbench.generation_display.load_diagram', return_value=payload):
                self.assertEqual(self.display(public)[0]['public_asset_previews'], {})

    def test_real_trusted_svg_is_available_without_current_exam_route(self):
        from services.diagram_assets import save_diagram
        with tempfile.TemporaryDirectory() as folder, patch('services.diagram_assets.ASSET_DIR', Path(folder)):
            asset = save_diagram({'kind': 'counting_rods', 'values': [1, 2]})
            item = self.display({**copy.deepcopy(PUBLIC), 'prompt': [asset]})[0]
            self.assertTrue(item['public_asset_previews'][asset['asset_id']].startswith('data:image/svg+xml;base64,'))
            (Path(folder) / (asset['asset_id'] + '.svg')).write_bytes(b'CORRUPTED')
            self.assertEqual(self.display({**copy.deepcopy(PUBLIC), 'prompt': [asset]})[0]['public_asset_previews'], {})

    def test_preview_cache_revalidates_changed_metadata_and_current_bytes(self):
        public = {**copy.deepcopy(PUBLIC), 'prompt': [{'type': 'asset', 'asset_id': 'a' * 64, 'alt': '公开图'}]}
        with tempfile.TemporaryDirectory() as folder, patch('services.diagram_assets.ASSET_DIR', Path(folder)), \
             patch('services.workbench.generation_display.diagram_asset_matches', side_effect=[True, False]) as check, \
             patch('services.workbench.generation_display.load_diagram', return_value=b'\x89PNG\r\n\x1a\nimage') as load:
            self.assertTrue(self.display(public)[0]['public_asset_previews'])
            self.assertTrue(self.display(public)[0]['public_asset_previews'])
            self.assertEqual(check.call_count, 1)
            self.assertEqual(load.call_count, 2)
            (Path(folder) / ('a' * 64 + '.json')).write_text('changed metadata')
            self.assertEqual(self.display(public)[0]['public_asset_previews'], {})
            self.assertEqual(check.call_count, 2)

    def test_merged_delta_updates_time_and_preserves_text(self):
        job = {}
        first = datetime(2026, 10, 22, 7, 0, tzinfo=timezone.utc)
        second = datetime(2026, 10, 22, 7, 0, 5, tzinfo=timezone.utc)
        with patch('services.api.job_run_events.datetime') as clock:
            clock.now.side_effect = [first, second]
            append_activity(job, 's', 'author', 0, {'event': 'message.delta', 'delta': '一'}, 'run_x')
            append_activity(job, 's', 'author', 0, {'event': 'message.delta', 'delta': '二'}, 'run_x')
        self.assertEqual(len(job['activity']), 1)
        self.assertEqual(job['activity'][0]['data']['delta'], '一二')
        self.assertEqual(job['activity'][0]['timestamp'], second.isoformat())


if __name__ == '__main__':
    unittest.main()
