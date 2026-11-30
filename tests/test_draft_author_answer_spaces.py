from unittest import TestCase
from services.draft_first.author_answer_spaces import validate_authored_answer_spaces
from tests.draft_fixture import node


class AuthoredAnswerSpaces(TestCase):
    def paper(self, text, status='EDITABLE_DRAFT'):
        return {'status': status, 'nodes': [node('space', 'answer_space', 'q1', 0, text)]}

    def test_label_only_real_generation_is_rejected(self):
        for text in ('作答区', '作文格（不少于400字）', ''):
            with self.assertRaisesRegex(ValueError, '没有实际书写行'):
                validate_authored_answer_spaces(self.paper(text))

    def test_literal_lines_and_inline_blanks_are_preserved(self):
        for text in ('作答区：\n________\n________', '（1）_____ （2）_____'):
            validate_authored_answer_spaces(self.paper(text))

    def test_explicitly_partial_paper_remains_editable(self):
        validate_authored_answer_spaces(self.paper('待补齐作答区', 'PARTIAL'))

    def test_composition_minimum_is_checked_not_just_mentioned(self):
        p = self.paper('作文格（不少于400字）\n________')
        with self.assertRaisesRegex(ValueError, '至少20行'):
            validate_authored_answer_spaces(p)
        p['nodes'][0]['text'] += '\n________' * 19
        validate_authored_answer_spaces(p)

    def test_composition_requirement_in_child_paragraph_is_checked(self):
        p=self.paper('作答区：\n________')
        p['nodes'] += [node('q1','question','s1',0,'写一篇习作。'),
                       node('requirement','paragraph','q1',1,'要求：不少于400字。')]
        with self.assertRaisesRegex(ValueError, '至少20行'):
            validate_authored_answer_spaces(p)
