"""Initial binding rejects malformed choices before any paid student generation."""
from copy import deepcopy
import unittest
from services.workbench.native_initial_choices import validate_initial_choices


def structure():
    return {'sections':[{'questions':[{'id':'q','kind':'multiple_choice','score_x100':300}]}]}


def binding(letters):
    return [{'selectors':['q/prompt/0'],'images':{f'r{i}':f'q/option/{letter}/0'
             for i,letter in enumerate(letters)}}]


class NativeInitialChoiceTests(unittest.TestCase):
    def test_cloze_alias_keeps_its_existing_single_choice_projection(self):
        value = structure(); value['sections'][0]['questions'][0]['kind'] = 'cloze'
        validate_initial_choices(value, binding('ABC'))
        with self.assertRaisesRegex(ValueError, 'COVERAGE_REQUIRED'):
            validate_initial_choices(value, [{'selectors':['q/prompt/0'],'images':{}}])
    def test_two_to_four_independent_choices_accept_exact_upper_or_lower_case(self):
        for letters in ('AB','ABC','ABCD','ab','abc','abcd'):
            before=(structure(),binding(letters))
            saved=deepcopy(before)
            validate_initial_choices(*before)
            self.assertEqual(before,saved)

    def test_prompt_only_cannot_silently_omit_frozen_choice_options(self):
        with self.assertRaisesRegex(ValueError,'CHOICE_COVERAGE_REQUIRED'):
            validate_initial_choices(structure(),[{'selectors':['q/prompt/0'],'images':{'r':'q/prompt/1'}}])

    def test_invented_ids_unknown_owner_and_parent_owner_are_rejected(self):
        for letters in [('AB','CD'),('ABCD','opt_a'),('opt_a','opt_b')]:
            with self.subTest(letters=letters),self.assertRaisesRegex(ValueError,'CHOICE_ID_INVALID'):
                validate_initial_choices(structure(),binding(letters))
        bad=binding('AB');bad[0]['images']['r0']='unknown/option/A/0'
        with self.assertRaisesRegex(ValueError,'CHOICE_OWNER_INVALID'):validate_initial_choices(structure(),bad)
        parent={'sections':[{'questions':[{'id':'parent','kind':'material_group','children':[
            {'id':'q','kind':'single_choice'}]}]}]}
        bad=binding('AB');bad[0]['images']['r0']='parent/option/A/0'
        with self.assertRaisesRegex(ValueError,'CHOICE_OWNER_INVALID'):validate_initial_choices(parent,bad)
        validate_initial_choices(parent,binding('AB'))

    def test_mixed_case_gaps_missing_first_letter_or_excess_choices_refuse(self):
        for letters in ('aB','Ab','AC','bc','A','ABCDE'):
            with self.subTest(letters=letters),self.assertRaises(ValueError):
                validate_initial_choices(structure(),binding(letters))

    def test_text_composite_and_multiple_blocks_count_real_option_ids_once(self):
        rows=[{'selectors':['q/prompt/0',['q/option/a/0','q/option/b/0']],'images':{}},
              {'selectors':['q/option/a/1'],'images':{'r':'q/option/b/1'}}]
        validate_initial_choices(structure(),rows)
        with self.assertRaises(ValueError):
            validate_initial_choices(structure(),[{'selectors':[['q/option/A/0','q/option/b/0']],'images':{}}])

    def test_each_choice_leaf_must_close_independently(self):
        value=structure();value['sections'][0]['questions'].append({'id':'other','kind':'single_choice'})
        with self.assertRaisesRegex(ValueError,'COVERAGE_REQUIRED:other'):
            validate_initial_choices(value,binding('ABC'))
        rows=binding('ABC')+[{'selectors':['other/prompt/0'],
                             'images':{'rX':'other/option/A/0','rY':'other/option/B/0'}}]
        validate_initial_choices(value,rows)
