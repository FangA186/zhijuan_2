"""Two-up print labels must never define parser citation coordinates."""
import unittest
from unittest.mock import Mock, patch

from services.workbench.structure_runtime import TemplateStructureRuntime
from services.workbench.structure_worker import _save
from services.workbench.structure_feedback import project_template_task


class PhysicalPageTests(unittest.TestCase):
    def test_page_and_schema_failures_do_not_advertise_unavailable_binding_repair(self):
        from services.workbench.structure_repair import repair_eligibility
        job = {'status': 'FAILED', 'output_mode': 'structure_only',
               'hermes_native_status': 'completed', 'hermes_run_id': 'run_known'}
        self.assertFalse(repair_eligibility({**job, 'error': '结构引用了不存在的原卷页码'})['eligible'])
        self.assertFalse(repair_eligibility({**job, 'hermes_output_valid': False})['eligible'])
        self.assertTrue(repair_eligibility({**job, 'error': 'NATIVE_IMAGE_BINDING_REQUIRED'})['eligible'])

    def test_fresh_whole_source_policy_never_overrides_explicit_cut_or_exclusions(self):
        for anchor, action, expected in [
                (None, 'replace', True), ('xml-p2', 'replace', False),
                (None, 'exclude', False)]:
            structure = {'native_binding_proposal': {'student_section_id': anchor,
                         'bindings': [{'action': action}]}}
            with patch('services.workbench.structure_binding_stage.annotate_structure_capability',
                       return_value=(structure, None)), \
                 patch('services.workbench.structure_binding_stage.validate_structure', side_effect=lambda x: x), \
                 patch('services.workbench.structure_binding_stage.compile_proposal',
                       side_effect=ValueError('stop-before-save')) as compile:
                from services.workbench.structure_binding_stage import prepare_structure_stages
                _, native, _, binding = prepare_structure_stages({}, {}, structure)
                self.assertIsNone(native)
                self.assertEqual(binding['status'], 'FAILED')
                self.assertEqual(compile.call_args.kwargs['preserve_all_sections'], expected)

    def test_historical_failure_has_safe_actionable_message_without_raw_content(self):
        job = {'job_id': 'j', 'job_kind': 'template_parse', 'status': 'FAILED',
               'stage': 'failed', 'error': '结构引用了不存在的原卷页码'}
        public = project_template_task(job, 'j')
        self.assertEqual(public['error_code'], 'HERMES_STRUCTURE_SOURCE_PAGE_INVALID')
        self.assertIn('页码校验失败', public['error'])
        job['error'] += ' private source content'
        self.assertIsNone(project_template_task(job, 'j')['error'])

    def test_schema_detail_keeps_safe_generic_failure_and_native_error_is_allowlisted(self):
        job = {'job_id': 'j', 'job_kind': 'template_parse', 'status': 'FAILED',
               'stage': 'failed', 'error_code': 'HERMES_OUTPUT_INVALID:TemplateStructureV1:anyOf:native_binding_proposal'}
        self.assertIn('未保存结构', project_template_task(job, 'j')['error'])
        job.update(error_code=None, error='NATIVE_SELECTOR_INVALID')
        self.assertIn('对应关系无效', project_template_task(job, 'j')['error'])

    def test_request_supplies_physical_coordinates_despite_printed_footer(self):
        bundle = {'pages': [{'page': p} for p in (1, 2, 3, 4)],
                  'segments': [{'source_id': 'p4', 'page': 4, 'kind': 'text',
                                'text': '第7页共8页 第8页共8页'}]}
        job = {'template_id': 't', 'job_id': 'j', 'deadline_utc': '2030-01-01T00:00:00Z'}
        request = TemplateStructureRuntime(adapter=Mock())._request(job, bundle)
        data = request.input_payload['input']
        self.assertEqual(data['source_page_contract']['allowed_pages'], [1, 2, 3, 4])
        self.assertEqual(data['source_segments'], bundle['segments'])

    def test_nonexistent_nested_page_is_still_rejected_without_saving(self):
        structure = {'template_id': 't', 'version': 1, 'sections': [{'questions': [
            {'source_pages': [4], 'children': [{'source_pages': [8]}]}]}]}
        with patch('services.workbench.structure_binding_stage.annotate_structure_capability',
                   return_value=(structure, None)), \
             patch('services.workbench.structure_binding_stage.validate_structure', side_effect=lambda x: x), \
             patch('services.workbench.structure_binding_stage.compile_proposal'), \
             patch('services.workbench.template_binding.save_structure_version') as save:
            with self.assertRaisesRegex(ValueError, '不存在的原卷页码'):
                _save({'template_id': 't'}, Mock(), {'pages': [{'page': 4}]}, structure)
            structure['sections'][0]['questions'][0]['children'] = []
            structure['material_groups'] = [{'source_pages': [8]}]
            with self.assertRaisesRegex(ValueError, '不存在的原卷页码'):
                _save({'template_id': 't'}, Mock(), {'pages': [{'page': 4}]}, structure)
            save.assert_not_called()


if __name__ == '__main__': unittest.main()
