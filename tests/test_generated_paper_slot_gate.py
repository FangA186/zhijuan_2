"""Export independently rejects stale or edited generated results before rendering."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from services.workbench.generated_paper import render_generated_artifacts
from services.workbench.reference_layout_errors import LayoutRenderError


class GeneratedPaperSlotGateTests(unittest.TestCase):
    def setUp(self):
        self.slot = {'slot_id': 's1', 'template_slot_id': 't1', 'kind': 'short_answer',
            'section_id': 'section1', 'order': 1, 'score_x100': 100, 'status': 'READY'}
        self.public = {key: value for key, value in self.slot.items() if key not in {'slot_id', 'status'}}
        self.public.update(local_id='generated1', children=[])
        self.job = {'status': 'COMPLETED', 'generation_mode': 'student_only',
            'slots': [self.slot], 'plan_snapshot': {'slots': [self.slot]},
            'spec_snapshot': {'total_score_x100': 100,
                'sections': [{'count': 1, 'total_score_x100': 100}]}}

    def test_edited_kind_score_or_identity_cannot_reach_renderer(self):
        for key, value in [('kind', 'essay'), ('score_x100', 200), ('order', 2),
                ('section_id', 'other'), ('template_slot_id', 'other')]:
            changed = deepcopy(self.public)
            changed[key] = value
            rows = [{'slot_id': 's1', 'candidate': {'public': changed}}]
            with self.subTest(key=key), patch('services.workbench.native_generated.render_native_generated') as render:
                with self.assertRaises(LayoutRenderError):
                    render_generated_artifacts(self.job, rows, {'backend': 'native_public_v1'}, {'version': 1})
                render.assert_not_called()

    def test_material_child_swap_preserving_total_is_rejected(self):
        child = deepcopy(self.public)
        group = {**self.slot, 'kind': 'material_group', 'score_x100': 300,
            'child_slots': [{**child, 'score_x100': 100}, {**child, 'order': 2,
                'template_slot_id': 't2', 'score_x100': 200}]}
        self.job.update(slots=[group], plan_snapshot={'slots': [group]},
            spec_snapshot={'total_score_x100': 300, 'sections': [{'count': 2, 'total_score_x100': 300}]})
        public = {**self.public, 'kind': 'material_group', 'children': [
            {**group['child_slots'][0], 'score_x100': 200}, {**group['child_slots'][1], 'score_x100': 100}]}
        with self.assertRaises(LayoutRenderError):
            render_generated_artifacts(self.job, [{'slot_id': 's1', 'candidate': {'public': public}}],
                {'backend': 'native_public_v1'}, {'version': 1})
