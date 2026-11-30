import unittest
from unittest.mock import patch

from services.workbench.template_completion import teacher_requirements


class TeacherRequirementsTests(unittest.TestCase):
    def _session(self, text='帮我根据这份试卷出一份'):
        return {'messages': [{'id': 'upload:1', 'role': 'user', 'text': text}],
                'state': {}}

    def test_supplementary_requirements_are_frozen_into_additional_prompt(self):
        hint = {'source': '试卷说明.docx', 'requirements': ['1、参考今年全国一卷题型。', '2、默写8分。']}
        with patch('services.workbench.requirements_hint.requirements_hint', return_value=hint):
            text = teacher_requirements(self._session())
        self.assertIn('帮我根据这份试卷出一份', text)
        self.assertIn('补充资料《试卷说明.docx》要求', text)
        self.assertIn('参考今年全国一卷题型', text)

    def test_without_hint_only_teacher_text_is_kept(self):
        with patch('services.workbench.requirements_hint.requirements_hint', return_value=None):
            text = teacher_requirements(self._session('只按我这句话出'))
        self.assertEqual(text, '只按我这句话出')


if __name__ == '__main__':
    unittest.main()
