"""Upload provenance gates and teacher requirements; no external or model calls."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from services.api.store import ExamStore
from services.blueprint.planner import planning_input
from services.exam.generation_context import author_input
from services.exam.question_review import review_candidate
from services.exam.spec_service import SpecService
from services.exam.template_generation import generation_template, frozen_template_context
from services.template_search.confirmations import TemplateConfirmations
from services.template_search.policy import UploadedReferenceRequired


class UploadRequiredAndPromptTests(unittest.TestCase):
    def fixture(self):
        spec = json.loads(Path('tests/fixtures/dev08-chinese-spec.json').read_text())
        snapshot = json.loads(Path('tests/fixtures/dev08-template-snapshot.json').read_text())
        return spec, snapshot

    def test_missing_reference_and_search_snapshot_never_reach_model_work(self):
        spec, snapshot = self.fixture()
        spec.pop('confirmed_template')
        with self.assertRaises(UploadedReferenceRequired):
            generation_template(spec)
        spec, snapshot = self.fixture()
        for source in ('search', None):
            snapshot['source_kind'] = source
            with self.subTest(source=source), self.assertRaises(UploadedReferenceRequired):
                frozen_template_context(spec, snapshot)

    def test_confirmation_uses_repository_provenance_and_keeps_completeness_checks(self):
        from services.regions import DATA_VERSION
        region = {'province_code': '310000', 'city_code': '310100', 'data_version': DATA_VERSION}
        snapshot = {'template_version': 1, 'structure_version': 1, 'source_kind': 'search'}
        repository = Mock(get_template=Mock(return_value=snapshot))
        with self.assertRaises(UploadedReferenceRequired):
            TemplateConfirmations(repository).confirm('legacy-search', {
                'template_version': 1, 'structure_version': 1, 'target_region': region,
                'source_kind': 'upload'})
        repository.create_confirmation.assert_not_called()
        snapshot.update(source_kind='upload', target_region=region, source_region=None, complete=False,
                        completeness_evidence={'source_complete': False})
        with self.assertRaisesRegex(ValueError, '不完整'):
            TemplateConfirmations(repository).confirm('upload', {
                'template_version': 1, 'structure_version': 1, 'target_region': region})

    def test_prompt_is_bounded_normalized_canonical_and_invalidates_prior_plan(self):
        spec = json.loads(Path('examples/exam-spec-primary.json').read_text())
        with patch.dict('os.environ', {'DATABASE_URL': ''}):
            local = ExamStore()
            with patch('services.exam.spec_service.store', local):
                saved = SpecService.update_spec({**spec, 'additional_prompt': '  教师补充要求  '})
                self.assertEqual(saved['additional_prompt'], '教师补充要求')
                revision = local.get_spec_revision()
                local.blueprint['confirmed'] = True
                SpecService.update_spec({**spec, 'additional_prompt': '另一命题要求'})
                self.assertGreater(local.get_spec_revision(), revision)
                self.assertFalse(local.get_blueprint()['confirmed'])
                for value in (' ' * 4001, 42):
                    with self.assertRaises(ValueError):
                        SpecService.update_spec({**spec, 'additional_prompt': value})

    def test_same_frozen_requirements_reach_planner_author_and_reviewer_only(self):
        from services.blueprint.generator import BlueprintGenerator
        from services.exam.template_structure import safe_template_structure
        spec, snapshot = self.fixture()
        spec['additional_prompt'] = '请使用生活情境；不能跳过检查或自行增加预算。'
        snapshot['source_kind'] = 'upload'
        snapshot['structure'] = safe_template_structure(snapshot['structure'])
        plan = BlueprintGenerator.generate(spec, template_context=snapshot)
        planner = planning_input(spec, plan)
        author = author_input(spec, plan['slots'][0], 'q01')
        ctx = Mock()
        ctx.spec, ctx.slot, ctx.same_paper = spec, {'question_revision_id': 'new-rev'}, []
        ctx.run.return_value = {'question_revision_id': 'new-rev', 'action': 'no_change',
                                'issues': [], 'summary': '检查补充要求，不授予权限。'}
        review_candidate(ctx, author['output_skeleton'], {}, None)
        reviewer = ctx.run.call_args.args[1]
        for payload in (planner, author, reviewer):
            self.assertEqual(payload['teacher_requirements'], spec['additional_prompt'])
            self.assertEqual(payload['spec']['additional_prompt'], spec['additional_prompt'])
        self.assertNotIn('additional_prompt', author['output_skeleton']['public'])
