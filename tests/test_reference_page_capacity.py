"""Reference pages have no count cutoff; all pages retain integrity checks."""
import copy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from services.agent_runtime.dsh.prompt import build_vision_blocks
from services.hermes_adapter.vision_input import build_user_input
from services.workbench.reference_page_vision import page_inputs, validate_readings
from tests.test_reference_page_vision import fixture


def pages(count):
    bundle, store = fixture()
    bundle['pages'] = [dict(bundle['pages'][0], page=n) for n in range(1, count + 1)]
    return bundle, store


class ReferencePageCapacityTests(TestCase):
    def test_all_pages_reach_both_transports_above_old_limit(self):
        for count in (12, 13, 15, 40):
            bundle, store = pages(count)
            images, manifest = page_inputs(bundle, store=store)
            self.assertEqual([r['page'] for r in manifest], list(range(1, count + 1)))
            for role in ('template_structure_parser', 'template_structure_repair'):
                request = SimpleNamespace(role=role, vision_inputs=images)
                dsh = build_vision_blocks(request)
                hermes = build_user_input(request, 'synthetic')[0]['content']
                self.assertEqual(sum(b['type'] == 'image' for b in dsh), count)
                self.assertEqual(sum(b['type'] == 'image_url' for b in hermes), count)

    def test_later_pages_still_require_integrity_and_unique_identity(self):
        bundle, store = pages(15)
        images, _ = page_inputs(bundle, store=store)
        for invalid in ('hash', 'duplicate', 'media'):
            altered = copy.deepcopy(list(images))
            if invalid == 'hash':
                altered[-1]['sha256'] = '0' * 64
            elif invalid == 'duplicate':
                altered[-1] = altered[0]
            else:
                altered[-1]['media_type'] = 'image/jpeg'
            request = SimpleNamespace(role='template_structure_parser', vision_inputs=altered)
            with self.assertRaises(ValueError):
                build_vision_blocks(request)
            with self.assertRaises(ValueError):
                build_user_input(request, 'synthetic')

    def test_byte_capacity_and_other_role_limits_remain(self):
        bundle, store = pages(15)
        with patch('services.workbench.reference_page_vision.settings.vision_max_bytes', 1):
            with self.assertRaisesRegex(ValueError, '视觉读取容量'):
                page_inputs(bundle, store=store)
        images, _ = page_inputs(bundle, store=store)
        with patch('services.api.settings.settings.vision_max_bytes', 1):
            with self.assertRaisesRegex(ValueError, 'INTEGRITY'):
                build_vision_blocks(SimpleNamespace(role='template_structure_parser', vision_inputs=images))
        for role in ('solver', 'material_image_reader'):
            request = SimpleNamespace(role=role, vision_inputs=images)
            with self.assertRaises(ValueError):
                build_vision_blocks(request)
            with self.assertRaises(ValueError):
                build_user_input(request, 'synthetic')

    def test_missing_fifteenth_reading_does_not_pass(self):
        bundle, store = pages(15)
        _, manifest = page_inputs(bundle, store=store)
        readings = [dict(source_id=r['source_id'], status='read', question_ids=[]) for r in manifest]
        payload = {'sections': [], 'unresolved': [], 'visual_readings': readings}
        context = {'reference_page_images': manifest}
        validate_readings(payload, context)
        payload['visual_readings'] = readings[:-1]
        with self.assertRaisesRegex(ValueError, 'COVERAGE_INCOMPLETE'):
            validate_readings(payload, context)
