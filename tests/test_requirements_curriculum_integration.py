import unittest
from services.curriculum import curriculum_service
from services.requirements.input import prepare_input
from tests.requirements_fixture import fixture


class RequirementsCurriculumIntegrationTests(unittest.TestCase):
    def test_real_curriculum_catalogue_and_synthetic_teacher_scope(self):
        materials = [m for m in curriculum_service.repo.get_all_materials() if m.is_visible
                     and m.subject_name == '语文' and m.grade_name == '高二' and '上册' in m.term_name]
        self.assertTrue(materials, 'local curriculum fixture is required')
        material = materials[0]
        values = {'title': '合成测试卷', 'subject_label': material.subject_name, 'grade_label': material.grade_name,
                  'textbook': material.title, 'module': material.term_name, 'material_id': material.id,
                  'region': '广东省深圳市', 'purpose': 'formal', 'duration_minutes': 150, 'total_score_x100': 200,
                  'taught_scope': {'topics': ['第四单元除外'], 'scope_confirmed': False}}
        session = {'state': {'structure': fixture()[2]}, 'files': [], 'messages': []}
        frozen = prepare_input(session, values)
        self.assertTrue(frozen['catalogue'])
        self.assertEqual(frozen['sources'][0]['text'], '第四单元除外')
        self.assertEqual(frozen['material']['id'], material.id)
