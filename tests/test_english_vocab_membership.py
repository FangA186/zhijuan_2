"""Archived real word-choice failure plus conservative English scope boundaries."""
import copy
import hashlib
import json
from pathlib import Path
import unittest

from services.validators.candidate import validate_candidate


class EnglishVocabularyMembershipTests(unittest.TestCase):
    def fixture(self):
        original = json.loads(Path('tests/fixtures/dev08-english-vocab-original.json').read_text())
        candidate = json.loads(Path('examples/candidate.json').read_text())
        candidate['public'] = original['public']
        candidate['private']['answers'][0].update(original['teacher_answer_bindings'][0])
        slot = {'slot_id': 'slot_001', 'kind': candidate['public']['kind'],
                'score_x100': candidate['public']['score_x100'], 'question_revision_id': 'archived-rev1'}
        return candidate, original['spec'], slot

    def scope(self, candidate, spec, slot):
        report = validate_candidate(candidate, slot, spec)
        return report, next(c for c in report['rule_checks'] if c['rule_id'] == 'ENGLISH_VOCAB_SCOPE')

    def with_words(self, spec, words):
        spec = copy.deepcopy(spec)
        snapshot = spec['english_constraints']
        snapshot['allowed_vocabulary'] = list(dict.fromkeys([*snapshot['allowed_vocabulary'], *words]))
        snapshot['constraints_hash'] = hashlib.sha256(json.dumps(
            {key: value for key, value in snapshot.items() if key != 'constraints_hash'},
            ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        return spec

    def test_original_generated_careless_answer_is_deterministic_fail(self):
        candidate, spec, slot = self.fixture()
        report, check = self.scope(candidate, spec, slot)
        self.assertEqual(check['status'], 'FAIL')
        self.assertFalse(check['manual_allowed'])
        self.assertEqual(report['overall_status'], 'FAIL')
        self.assertIn('careless', check['evidence_summary'])

    def test_allowed_correct_word_casefold_still_needs_teaching_review(self):
        candidate, spec, slot = self.fixture()
        candidate['private']['answers'][0]['correct_option_ids'] = ['opt_c']
        candidate['public']['options'][2]['content'][0]['text'] = 'ACCURATE'
        _report, check = self.scope(candidate, spec, slot)
        self.assertEqual(check['status'], 'REVIEW')
        self.assertTrue(check['manual_allowed'])

    def test_sentence_options_do_not_fail_from_incidental_words(self):
        candidate, spec, slot = self.fixture()
        candidate['public']['options'][1]['content'][0]['text'] = 'He was careless yesterday.'
        _report, check = self.scope(candidate, spec, slot)
        self.assertEqual(check['status'], 'REVIEW')

    def test_inflected_registered_base_is_review_not_fail(self):
        candidate, spec, slot = self.fixture()
        registered = next(word for word in spec['english_constraints']['allowed_vocabulary'] if word == 'accurate')
        candidate['public']['options'][1]['content'][0]['text'] = registered + 's'
        _report, check = self.scope(candidate, spec, slot)
        self.assertEqual(check['status'], 'REVIEW')

    def test_common_inflection_is_review_but_careless_is_not_an_inflection_of_care(self):
        candidate, spec, slot = self.fixture()
        spec = self.with_words(spec, ['have', 'care', 'careful'])
        for word in ('has', 'had', 'having'):
            candidate['public']['options'][1]['content'][0]['text'] = word
            _report, check = self.scope(candidate, spec, slot)
            self.assertEqual(check['status'], 'REVIEW')
        candidate['public']['options'][1]['content'][0]['text'] = 'careless'
        _report, check = self.scope(candidate, spec, slot)
        self.assertEqual(check['status'], 'FAIL')

    def test_single_letter_options_are_not_examined_vocabulary_words(self):
        candidate, spec, slot = self.fixture()
        for option in candidate['public']['options']:
            option['content'][0]['text'] = option['id'][-1].upper()
        _report, check = self.scope(candidate, spec, slot)
        self.assertEqual(check['status'], 'REVIEW')

    def test_function_words_and_contractions_keep_uncertain_grammar_in_review(self):
        candidate, spec, slot = self.fixture()
        for word in ('in', 'would', "don't"):
            candidate['public']['options'][1]['content'][0]['text'] = word
            _report, check = self.scope(candidate, spec, slot)
            self.assertEqual(check['status'], 'REVIEW')

    def test_registered_go_and_do_irregular_forms_keep_review(self):
        for base, words in (('go', ('go', 'went', 'gone', 'going')),
                            ('do', ('do', 'did', 'does', 'doing'))):
            candidate, spec, slot = self.fixture()
            spec = self.with_words(spec, [base])
            for option, word in zip(candidate['public']['options'], words, strict=True):
                option['content'][0]['text'] = word
            _report, check = self.scope(candidate, spec, slot)
            with self.subTest(base=base):
                self.assertEqual(check['status'], 'REVIEW')

    def test_nested_group_leaf_and_multiple_choice_correct_words_are_checked(self):
        candidate, spec, slot = self.fixture()
        child = copy.deepcopy(candidate['public'])
        candidate['public'].update(kind='material_group', options=[], children=[child], score_x100=0)
        _report, check = self.scope(candidate, spec, {**slot, 'kind': 'material_group'})
        self.assertEqual(check['status'], 'FAIL')
        candidate['public'] = child
        candidate['public']['kind'] = 'multiple_choice'
        candidate['private']['answers'][0]['correct_option_ids'] = ['opt_b', 'opt_c']
        _report, check = self.scope(candidate, spec, {**slot, 'kind': 'multiple_choice'})
        self.assertEqual(check['status'], 'FAIL')
