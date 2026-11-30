"""Score closure: split evenly only when exact, otherwise leave the total open."""
import unittest

from services.workbench.structure_score_normalization import normalize_score_closure


def section(section_score, question_scores):
    return {'id': 's', 'title': '一', 'score_x100': section_score,
            'questions': [{'id': f'q{i}', 'score_x100': value, 'children': []}
                          for i, value in enumerate(question_scores, 1)]}


class ScoreClosureTests(unittest.TestCase):
    def test_even_split_when_every_question_is_unknown(self):
        value = {'sections': [section(500, [None] * 5)]}
        normalize_score_closure(value)
        self.assertEqual([q['score_x100'] for q in value['sections'][0]['questions']], [100] * 5)
        self.assertEqual(value['sections'][0]['score_x100'], 500)

    def test_uneven_split_leaves_questions_open(self):
        value = {'sections': [section(500, [None] * 3)]}
        normalize_score_closure(value)
        self.assertEqual([q['score_x100'] for q in value['sections'][0]['questions']], [None] * 3)

    def test_known_but_inconsistent_total_becomes_open(self):
        value = {'sections': [section(500, [1000])]}
        normalize_score_closure(value)
        self.assertIsNone(value['sections'][0]['score_x100'])

    def test_consistent_scores_are_untouched(self):
        value = {'sections': [section(300, [100, 200])]}
        normalize_score_closure(value)
        self.assertEqual(value['sections'][0]['score_x100'], 300)
        self.assertEqual(value['sections'][0]['questions'][1]['score_x100'], 200)

    def test_children_scores_are_counted(self):
        value = {'sections': [{'id': 's', 'title': '一', 'score_x100': 300, 'questions': [
            {'id': 'g', 'score_x100': None, 'children': [
                {'id': 'c1', 'score_x100': 100, 'children': []},
                {'id': 'c2', 'score_x100': 200, 'children': []}]}]}]}
        normalize_score_closure(value)
        self.assertEqual(value['sections'][0]['score_x100'], 300)


if __name__ == '__main__':
    unittest.main()
