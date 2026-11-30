from unittest import TestCase
from services.draft_first.difficulty import normalize_difficulty
from services.draft_first.guidance_values import remember_form
from services.workbench.guidance_facts import known_facts
from services.draft_first.worker import _role_payload
from tests.test_draft_worker import job


class DraftDifficultyTests(TestCase):
    def test_supported_levels_reach_author_and_saved_form(self):
        for level in ['easy','medium','hard','competition']:
            values = normalize_difficulty({'difficulty_level': level})
            state = {}
            remember_form(state,values)
            self.assertEqual(known_facts({'state':state},None,None)['difficulty_level'],level)
            current = job('draft_generation')
            current['input']['spec']['difficulty_level'] = values['difficulty_level']
            role,payload = _role_payload(current)
            self.assertEqual(role,'draft_author')
            self.assertEqual(payload['spec']['difficulty_level'],level)

    def test_older_request_defaults_without_mutating_it(self):
        old = {'title':'test'}
        self.assertEqual(normalize_difficulty(old)['difficulty_level'],'medium')
        self.assertNotIn('difficulty_level',old)

    def test_invalid_level_is_rejected(self):
        for level in [None,{},[],1,True,'expert','']:
            with self.subTest(level=level), self.assertRaisesRegex(ValueError,'难度'):
                normalize_difficulty({'difficulty_level':level})

    def test_presets_use_canonical_percentages(self):
        expected = {
            'easy': (70, 25, 5), 'medium': (50, 30, 20),
            'hard': (30, 40, 30), 'competition': (10, 30, 60),
        }
        for level, parts in expected.items():
            with self.subTest(level=level):
                distribution = dict(zip(('basic', 'medium', 'advanced'), parts, strict=True))
                self.assertEqual(normalize_difficulty({'difficulty_level': level}), {
                    'difficulty_level': level, 'difficulty_distribution': distribution,
                })
        with self.assertRaisesRegex(ValueError, '预设'):
            normalize_difficulty({
                'difficulty_level': 'medium',
                'difficulty_distribution': {'basic': 100, 'medium': 0, 'advanced': 0},
            })

    def test_custom_distribution_requires_exact_integer_percentages(self):
        valid = {'basic': 42, 'medium': 58, 'advanced': 0}
        values = {'difficulty_level': 'custom', 'difficulty_distribution': valid}
        self.assertEqual(normalize_difficulty(values), values)
        self.assertIsNot(normalize_difficulty(values)['difficulty_distribution'], valid)
        with self.assertRaisesRegex(ValueError, '100%'):
            normalize_difficulty({'difficulty_level': 'custom'})
        for invalid in [
            None, [42, 58, 0], {'basic': 42, 'medium': 58}, {**valid, 'extra': 0},
            {**valid, 'basic': True, 'medium': 99}, {**valid, 'basic': 42.0},
            {**valid, 'basic': '42'}, {**valid, 'basic': 41},
            {'basic': -1, 'medium': 101, 'advanced': 0},
        ]:
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, '100%'):
                normalize_difficulty({**values, 'difficulty_distribution': invalid})

    def test_setup_projection_preserves_saved_custom_and_resolves_legacy(self):
        from unittest.mock import patch
        from services.draft_first.setup_state import setup_projection
        for saved, expected in [
            ({'difficulty_level': 'hard'}, {'basic': 30, 'medium': 40, 'advanced': 30}),
            ({'difficulty_level': 'custom',
              'difficulty_distribution': {'basic': 2, 'medium': 38, 'advanced': 60}},
             {'basic': 2, 'medium': 38, 'advanced': 60}),
        ]:
            with self.subTest(saved=saved), patch(
                'services.draft_first.setup_state.database_epoch', return_value='epoch',
            ), patch('services.requirements.source_state.assert_source_state'):
                state = {'draft_setup': {'source_epoch': 'epoch', 'values': saved}}
                projected = setup_projection(None, 'session', state)
                self.assertEqual(projected['values']['difficulty_level'], saved['difficulty_level'])
                self.assertEqual(projected['values']['difficulty_distribution'], expected)
                projected['values']['difficulty_distribution']['basic'] = 0
                if 'difficulty_distribution' in saved:
                    self.assertEqual(saved['difficulty_distribution'], expected)
                else:
                    self.assertNotIn('difficulty_distribution', saved)

    def test_input_freezes_difficulty_for_both_reference_paths(self):
        from contextlib import ExitStack
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from services.draft_first.input import prepare_draft_input
        from services.material_understanding.sources import epoch

        curriculum = SimpleNamespace(repo=Mock())
        curriculum.repo.get_material_by_id.return_value = SimpleNamespace(
            id='book', is_visible=True, title='教材',
        )
        curriculum.repo.get_chapter_tree.return_value = [{'id': 'chapter', 'title': '第一章'}]
        values = {
            'title': '练习卷', 'region': '成都市', 'duration_minutes': 45, 'purpose': 'practice',
            'material_id': 'book', 'taught_scope': {'topics': ['第一章']},
            'difficulty_level': 'custom',
            'difficulty_distribution': {'basic': 10, 'medium': 70, 'advanced': 20},
        }
        for understands_material in (False, True):
            with self.subTest(understands_material=understands_material), ExitStack() as mocks:
                session = {
                    'exam_id': 'exam', 'version': 1, 'files': [], 'messages': [],
                    'state': {'structure': {'header': {}, 'layout': {}, 'sections': []}},
                }
                if understands_material:
                    session['state']['material_understanding'] = {
                        'status': 'COMPLETED', 'input_epoch': epoch(session),
                    }
                returns = {
                    'services.draft_first.input.collect_sources': [],
                    'services.draft_first.input.source_state': {},
                    'services.draft_first.reference_policy.prepare_reference_contract': [],
                    'services.material_understanding.draft_input.collect': ({'sources': []}, (), 'epoch'),
                    'services.material_understanding.draft_input.source_state': {},
                    'services.requirements.vision.manifest': [],
                    'services.workbench.duration_sources.validate_choice': None,
                }
                for target, result in returns.items():
                    mocks.enter_context(patch(target, return_value=result))
                frozen = prepare_draft_input(session, values, curriculum=curriculum)
                for data in (frozen['spec'], frozen['values']):
                    self.assertEqual(data['difficulty_level'], 'custom')
                    self.assertEqual(data['difficulty_distribution'], values['difficulty_distribution'])
                self.assertEqual(frozen['spec']['content_outline']['reference_question_policy'], 'strict')
