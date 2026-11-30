import unittest
from services.workbench.duration_sources import collect, apply_guidance, validate_choice


def session(text='', material='考试时间：60分钟'):
    return {'state': {'mineru_outline': {'headings': ['听力']}},
            'messages': [{'id': 'm', 'role': 'user', 'text': text}],
            'files': [{'id': 'file', 'template_id': 'template', 'kind': 'original', 'name': '模板.docx'}]}


def loader(text):
    return lambda _: {'complete': True, 'errors': [], 'assets': [
        {'asset_id': 'file', 'role': 'original'}],
        'segments': [{'kind': 'text', 'text': text}]}


class DurationTests(unittest.TestCase):
    def test_blank_outline_still_reads_duration(self):
        value = collect(session(), loader=loader('考试时间：60分钟'))
        self.assertEqual([c['minutes'] for c in value['candidates']], [60])

    def test_absent_stays_empty_and_scores_are_not_durations(self):
        self.assertEqual(collect(session(), loader=loader('满分60分，每题2分钟'))['candidates'], [])

    def test_multiple_sources_are_grouped_with_provenance(self):
        value = collect(session('考试时长90分钟'), loader=loader('考试时间60分钟'))
        self.assertTrue(value['conflict'])
        self.assertEqual([c['minutes'] for c in value['candidates']], [60,90])
        self.assertEqual(value['candidates'][1]['sources'][0]['label'], '你的文字要求')

    def test_equal_values_and_hours_are_deduplicated(self):
        value = collect(session('考试时间一小时'), loader=loader('考试时间60分钟'))
        self.assertFalse(value['conflict'])
        self.assertEqual(len(value['candidates'][0]['sources']), 2)

    def test_revised_message_and_material_replace_original(self):
        data = session('考试时长90分钟')
        data['state'].update(message_text_revisions={'m': '考试时间120分钟'},
                             material_text_overrides={'file': '考试时间2小时'})
        value = collect(data, loader=loader('考试时间60分钟'))
        self.assertEqual([c['minutes'] for c in value['candidates']], [120])

    def test_conflict_requires_current_source_confirmation(self):
        from unittest.mock import patch
        facts = collect(session('考试时长90分钟'), loader=loader('考试时间60分钟'))
        with patch('services.workbench.duration_sources.collect', return_value=facts):
            with self.assertRaisesRegex(ValueError, '多个'):
                validate_choice({}, {'duration_minutes': 60})
            self.assertEqual(validate_choice({}, {'duration_minutes': 90, 'duration_sources_hash': facts['hash']}), facts)

    def test_supplementary_source_and_teacher_message_both_participate(self):
        data = session('考试时间120分钟')
        data['files'].append({'id':'supp', 'template_id':'template', 'kind':'original',
                              'name':'设计要求.docx', 'source_purpose':'supplementary'})
        bundle = loader('考试时间60分钟')('template')
        bundle['supplementary'] = {'schema_version':1, 'groups':[{
            'source_purpose':'supplementary', 'complete':True, 'errors':[],
            'assets':[{'asset_id':'supp', 'role':'original'}],
            'segments':[{'kind':'text','text':'考试时长90分钟'}]}]}
        facts = collect(data, loader=lambda _: bundle)
        self.assertEqual([c['minutes'] for c in facts['candidates']], [60,90,120])
        self.assertEqual(facts['candidates'][1]['sources'][0]['label'], '设计要求.docx')

    def test_absent_source_does_not_inherit_a_default_duration(self):
        from unittest.mock import patch
        guidance = {'known_values': {'duration_minutes':60}}
        with patch('services.workbench.duration_sources.collect', return_value={
                'candidates':[], 'hash':'empty', 'conflict':False}):
            apply_guidance({'state':{}}, guidance)
        self.assertNotIn('duration_minutes', guidance['known_values'])
