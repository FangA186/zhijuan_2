"""Offline scope expansion retains explicit lessons without widening the scope."""
import unittest
from unittest.mock import patch

from services.curriculum.scope_expander import resolve_curriculum_topics


POEMS = ['峨眉山月歌', '江南逢李龟年', '行军九日思长安故园', '夜上受降城闻笛']
TREE = [
    {'title': '第一单元', 'child_nodes': [{'title': '第一课 春'}]},
    {'title': '第二单元', 'child_nodes': [{'title': '第二课 散步'}]},
    {'title': '第三单元', 'child_nodes': [
        {'title': '从百草园到三味书屋'},
        {'title': '课外古诗词诵读', 'child_nodes': [{'title': name} for name in POEMS]},
    ]},
]


class CurriculumScopeExpanderTests(unittest.TestCase):
    def resolve(self, topics):
        with patch('services.curriculum.scope_expander.curriculum_service.repo.get_chapter_tree',
                   return_value=TREE):
            return resolve_curriculum_topics('fixture-material', topics)

    def test_units_and_explicit_poems_are_combined_without_other_unit_lessons(self):
        result = self.resolve(['第一单元至第二单元', *POEMS])
        self.assertEqual(result, ['春', '散步', *POEMS])

    def test_combined_form_text_keeps_book_titled_poems(self):
        result = self.resolve(['第一单元至第二单元；课外古诗：《' + '》、《'.join(POEMS) + '》'])
        self.assertEqual(result, ['春', '散步', *POEMS])

    def test_poem_only_does_not_default_to_first_two_units(self):
        self.assertEqual(self.resolve([POEMS[0]]), [POEMS[0]])

    def test_unmatched_scope_is_preserved_without_invented_units(self):
        for scope in (['尚未识别的考点'], ['课本75页和76页的四首课外古诗']):
            self.assertEqual(self.resolve(scope), scope)

    def test_explicit_lesson_already_in_units_is_not_duplicated(self):
        self.assertEqual(self.resolve(['第一单元至第二单元', '散步']), ['春', '散步'])

    def test_partial_title_does_not_select_another_lesson(self):
        scope = ['江南逢李龟年赏析']
        self.assertEqual(self.resolve(scope), scope)
